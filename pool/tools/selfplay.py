"""A tiny heuristic policy + self-play driver used by the benchmark and tests.

Not an AI opponent — just enough to drive full games headlessly so we can verify
games always terminate and measure shots/sec (the RL-readiness gate). The policy
aims the cue at a random legal target with a little angular noise.
"""

from __future__ import annotations

import math

import numpy as np

from pool.engine import constants as C
from pool.engine import geometry as G
from pool.engine.game import PoolGame
from pool.engine.state import Phase, Result, ShotAction


def _random_legal_cue_pos(game: PoolGame, rng: np.random.Generator) -> tuple[float, float]:
    kitchen = game.state.kitchen_only
    for _ in range(500):
        x = rng.uniform(C.BALL_RADIUS, C.HEAD_STRING_X if kitchen else C.TABLE_LENGTH - C.BALL_RADIUS)
        y = rng.uniform(C.BALL_RADIUS, C.TABLE_WIDTH - C.BALL_RADIUS)
        if game.placement_legal((x, y)):
            return (x, y)
    return tuple(C.HEAD_SPOT)  # fallback


def choose_action(game: PoolGame, rng: np.random.Generator) -> ShotAction:
    st = game.state
    cue_pos = None
    if st.ball_in_hand:
        cue_pos = _random_legal_cue_pos(game, rng)
    cue_xy = np.array(cue_pos if cue_pos is not None else st.table.cue().pos)

    if st.phase is Phase.BREAK:
        # Aim down the table at the rack and hit it hard.
        target = C.FOOT_SPOT
        angle = math.atan2(target[1] - cue_xy[1], target[0] - cue_xy[0])
        return ShotAction(angle=angle, power=1.0, cue_ball_pos=cue_pos)

    targets = game.current_legal_targets()
    if targets:
        tnum = rng.choice(sorted(targets))
        tpos = st.table.by_number(int(tnum)).pos
        base = math.atan2(tpos[1] - cue_xy[1], tpos[0] - cue_xy[0])
        angle = base + rng.normal(0.0, 0.06)
    else:
        angle = rng.uniform(0, 2 * math.pi)
    power = float(rng.uniform(0.45, 0.9))
    return ShotAction(angle=angle, power=power, cue_ball_pos=cue_pos)


def play_game(seed: int, max_shots: int = 400) -> dict:
    """Play one self-play game. Returns stats incl. shot count and result."""
    game = PoolGame(seed=seed)
    rng = np.random.default_rng(seed * 2 + 1)
    shots = 0
    while game.state.result is Result.ONGOING and shots < max_shots:
        action = choose_action(game, rng)
        game.apply_shot(action, record_frames=False)
        shots += 1
    return {
        "seed": seed,
        "shots": shots,
        "result": game.state.result,
        "finished": game.state.result is not Result.ONGOING,
    }
