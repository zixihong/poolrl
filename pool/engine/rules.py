"""8-ball rules state machine (GamePigeon flavored).

A single pure function, :func:`evaluate`, advances a :class:`GameState` given the
physical :class:`ShotResult` the simulator produced. It never touches physics or
pygame, so it is unit-testable by feeding it hand-built ``ShotResult`` objects.

Evaluation order (priority matters):
    1. Respot the 8 if it dropped on the break (no instant loss on the break).
    2. Detect fouls (scratch, cue off, no contact, wrong ball first, no-rail).
    3. Break legality / break scratch (returns early).
    4. 8-ball game-ending outcomes (win / loss) (returns early).
    5. Open-table group assignment.
    6. Continue-shooting vs. pass-turn (+ ball-in-hand on a foul).
"""

from __future__ import annotations

from typing import Optional

import numpy as np

from pool.engine import constants as C
from pool.engine.config import GameConfig
from pool.engine.state import (
    EventType,
    GameState,
    Group,
    Phase,
    Result,
    ShotResult,
    group_of,
)

CUE = C.CUE_NUMBER
EIGHT = C.EIGHT_NUMBER


def _group_numbers(g: Group) -> tuple[int, ...]:
    if g is Group.SOLIDS:
        return C.SOLID_NUMBERS
    if g is Group.STRIPES:
        return C.STRIPE_NUMBERS
    return ()


def _respot_eight(state: GameState) -> None:
    """Return the 8 to the table near the foot spot (used after an 8-on-break)."""
    eight = state.table.by_number(EIGHT)
    occupied = [b.pos for b in state.table.on_table() if b.number != EIGHT]
    spot = C.FOOT_SPOT.astype(float).copy()
    step = C.BALL_DIAMETER
    for k in range(200):  # walk toward the foot rail until a clear spot is found
        cand = spot + np.array([k * step * 0.5, 0.0])
        if cand[0] > C.TABLE_LENGTH - C.BALL_RADIUS:
            cand = spot - np.array([k * step * 0.5, 0.0])
        if all(np.hypot(*(cand - p)) >= C.BALL_DIAMETER for p in occupied):
            spot = cand
            break
    from pool.engine.state import BallState

    eight.pos = spot
    eight.vel = np.zeros(2)
    eight.state = BallState.ON_TABLE


def _eight_pocket(result: ShotResult) -> Optional[int]:
    for ev in result.events:
        if ev.a == EIGHT and ev.type is EventType.BALL_POCKETED:
            return ev.pocket
    return None


def _pass_turn(state: GameState, foul: Optional[str], kitchen: bool) -> None:
    state.current = state.current.other
    state.ball_in_hand = foul is not None
    state.kitchen_only = kitchen
    state.foul = foul
    state.called_pocket = None


def _keep_turn(state: GameState) -> None:
    state.ball_in_hand = False
    state.kitchen_only = False
    state.foul = None
    state.called_pocket = None


def evaluate(state: GameState, result: ShotResult, gcfg: GameConfig) -> GameState:
    """Mutate and return ``state`` for the just-completed shot of ``state.current``."""
    state.table = result.end_state
    shooter = state.current
    was_break = state.phase is Phase.BREAK

    pocketed = list(result.pocketed)
    off = list(result.balls_off_table)

    # Pre-shot object balls on the table = still up + dropped + knocked off.
    pre_on = set(state.table.numbers_on_table()) | set(pocketed) | set(off)
    pre_on.discard(CUE)

    def cleared_before(g: Group) -> bool:
        return g in (Group.SOLIDS, Group.STRIPES) and not (set(_group_numbers(g)) & pre_on)

    # --- 1. 8 on the break: respot, never an instant loss ---------------------
    if was_break and (EIGHT in pocketed or EIGHT in off):
        if EIGHT in pocketed:
            pocketed.remove(EIGHT)
        off = [x for x in off if x != EIGHT]
        _respot_eight(state)

    # --- 2. foul detection ----------------------------------------------------
    foul: Optional[str] = None
    break_scratch = False
    if result.cue_scratched:
        foul = "scratch (cue ball pocketed)"
        break_scratch = was_break
    elif CUE in off:
        foul = "cue ball off the table"
        break_scratch = was_break
    elif result.first_contact is None:
        foul = "no ball contacted"
    else:
        sg = state.groups[shooter]
        if sg in (Group.SOLIDS, Group.STRIPES):
            if cleared_before(sg):
                if result.first_contact != EIGHT:
                    foul = "wrong ball first (must hit the 8)"
            elif group_of(result.first_contact) is not sg:
                foul = "wrong ball first"
        elif not was_break and result.first_contact == EIGHT:
            foul = "8 hit first on an open table"

    if foul is None and gcfg.no_rail_foul and result.first_contact is not None:
        object_pocketed = any(p != CUE for p in pocketed)
        if result.cushions_after_contact == 0 and not object_pocketed:
            foul = "no rail after contact"

    # --- 3. the break ---------------------------------------------------------
    if was_break:
        object_pocketed = any(p != CUE for p in pocketed)
        if result.first_contact is None:
            foul = "illegal break (no contact)"
        elif (
            not object_pocketed
            and result.cushions_after_contact < gcfg.legal_break_min_rails
        ):
            foul = foul or "illegal break (not enough rails to a cushion)"

        state.phase = Phase.OPEN  # the table is always open after the break
        if foul:
            _pass_turn(state, foul, kitchen=break_scratch)
        elif object_pocketed:
            _keep_turn(state)  # made a ball on the break -> shoot again (table open)
        else:
            _pass_turn(state, None, kitchen=False)
        return state

    # --- 4. 8-ball game-ending outcomes --------------------------------------
    if EIGHT in pocketed or EIGHT in off:
        sg = state.groups[shooter]
        legal = (
            sg in (Group.SOLIDS, Group.STRIPES)
            and cleared_before(sg)
            and foul is None
            and EIGHT not in off
        )
        if legal and gcfg.call_pocket_on_8:
            legal = (
                state.called_pocket is not None
                and _eight_pocket(result) == state.called_pocket
            )
        won = legal
        state.phase = Phase.GAME_OVER
        state.result = _win_for(shooter if won else shooter.other)
        state.foul = None if won else (foul or "illegal 8-ball")
        return state

    # --- 5. open-table group assignment --------------------------------------
    if state.phase is Phase.OPEN and foul is None:
        made_objs = [p for p in pocketed if p not in (CUE, EIGHT)]
        if made_objs:
            g = group_of(made_objs[0])
            other = Group.STRIPES if g is Group.SOLIDS else Group.SOLIDS
            state.groups[shooter] = g
            state.groups[shooter.other] = other
            state.phase = Phase.PLAYING

    # --- 6. continue vs. pass -------------------------------------------------
    if foul is not None:
        _pass_turn(state, foul, kitchen=False)
        return state

    sg = state.groups[shooter]
    if sg in (Group.SOLIDS, Group.STRIPES):
        made_continue = any(group_of(p) is sg for p in pocketed)
    else:  # still open (legal shot that pocketed nothing assignable)
        made_continue = any(p not in (CUE, EIGHT) for p in pocketed)

    if made_continue:
        _keep_turn(state)
    else:
        _pass_turn(state, None, kitchen=False)
    return state


def _win_for(player) -> Result:
    from pool.engine.state import Player

    return Result.P1_WIN if player is Player.P1 else Result.P2_WIN


__all__ = ["evaluate"]
