"""PoolGame: the facade both the human UI and the future RL env call.

It owns a :class:`GameState`, validates cue-ball placement, and exposes the one
method that matters — :meth:`apply_shot` — which simulates a shot and runs the
rules. The human loop calls it with ``record_frames=True`` to animate; the RL
``step`` will call it with ``record_frames=False`` and map the outputs to
``(obs, reward, terminated, info)``.
"""

from __future__ import annotations

from typing import Optional

import numpy as np

from pool.engine import constants as C
from pool.engine import geometry as G
from pool.engine import rules
from pool.engine.config import GameConfig, PhysicsConfig
from pool.engine.rack import build_rack
from pool.engine.simulate import simulate_shot
from pool.engine.state import (
    GameState,
    Group,
    Phase,
    Player,
    Result,
    ShotAction,
    ShotResult,
    group_of,
)


class PoolGame:
    def __init__(
        self,
        gcfg: Optional[GameConfig] = None,
        pcfg: Optional[PhysicsConfig] = None,
        seed: int = 0,
        rack_jitter: float = 0.05,
    ) -> None:
        self.gcfg = gcfg or GameConfig()
        self.pcfg = pcfg or PhysicsConfig()
        self.rack_jitter = rack_jitter
        self._seed = seed
        self._state: GameState = self.reset(seed)

    # ------------------------------------------------------------------ #
    @property
    def state(self) -> GameState:
        return self._state

    def reset(self, seed: Optional[int] = None) -> GameState:
        if seed is not None:
            self._seed = seed
        rng = np.random.default_rng(self._seed)
        table = build_rack(rng, jitter=self.rack_jitter)
        self._state = GameState(
            table=table,
            phase=Phase.BREAK,
            current=Player.P1,
            groups={Player.P1: Group.UNASSIGNED, Player.P2: Group.UNASSIGNED},
            ball_in_hand=True,  # the breaker may place the cue anywhere in the kitchen
            kitchen_only=True,
            result=Result.ONGOING,
        )
        return self._state

    # ------------------------------------------------------------------ #
    def placement_legal(self, pos, kitchen_only: Optional[bool] = None) -> bool:
        """Is ``pos`` a legal cue-ball placement in the current state?"""
        p = np.asarray(pos, dtype=float)
        if not G.point_on_table(p):
            return False
        kitchen = self._state.kitchen_only if kitchen_only is None else kitchen_only
        if kitchen and not G.point_in_kitchen(p):
            return False
        for b in self._state.table.on_table():
            if b.is_cue:
                continue
            if np.hypot(*(p - b.pos)) < C.BALL_DIAMETER:
                return False
        return True

    def legal_action(self, action: ShotAction) -> bool:
        """Validate an action before applying it (placement + game-over check)."""
        if self._state.result is not Result.ONGOING:
            return False
        if action.cue_ball_pos is not None:
            if not self.placement_legal(action.cue_ball_pos):
                return False
        elif self._state.ball_in_hand:
            # No placement supplied: the cue must already sit in a legal spot.
            if not self.placement_legal(self._state.table.cue().pos):
                return False
        return True

    def current_legal_targets(self) -> set[int]:
        """Ball numbers the current player may legally contact first."""
        st = self._state
        if st.result is not Result.ONGOING:
            return set()
        on = st.table.numbers_on_table()
        sg = st.groups[st.current]
        if st.phase is Phase.BREAK:
            return on - {C.CUE_NUMBER}
        if sg in (Group.SOLIDS, Group.STRIPES):
            own = {n for n in on if group_of(n) is sg}
            if own:
                return own
            return {C.EIGHT_NUMBER} & on  # group cleared -> on the 8
        # open table: anything but the 8 (and the cue)
        return on - {C.CUE_NUMBER, C.EIGHT_NUMBER}

    def apply_shot(
        self, action: ShotAction, record_frames: bool = True
    ) -> tuple[ShotResult, GameState]:
        """Simulate ``action`` and advance the game. Returns (result, new state)."""
        if self._state.result is not Result.ONGOING:
            raise RuntimeError("game is over; call reset()")
        if action.cue_ball_pos is not None and not self.placement_legal(action.cue_ball_pos):
            raise ValueError("illegal cue-ball placement")
        result = simulate_shot(self._state.table, action, self.pcfg, record_frames)
        new_state = rules.evaluate(self._state, result, self.gcfg)
        return result, new_state


__all__ = ["PoolGame"]
