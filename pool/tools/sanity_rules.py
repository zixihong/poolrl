"""Headless rules checks (no pygame), driven by synthetic shot results.

Run: ``python -m pool.tools.sanity_rules``

The rules engine is a pure function of (GameState, ShotResult, GameConfig), so we
can validate every branch by hand-building shot results instead of trying to coax
the physics into rare outcomes (scratches, exact 8-ball finishes, etc.).
"""

from __future__ import annotations

import numpy as np

from pool.engine import constants as C
from pool.engine import rules
from pool.engine.config import GameConfig
from pool.engine.state import (
    Ball,
    BallState,
    GameState,
    Group,
    Phase,
    Player,
    Result,
    ShotResult,
    TableState,
)


def build_table(pocketed: set[int] = frozenset(), off: set[int] = frozenset()) -> TableState:
    balls = []
    for n in C.ALL_NUMBERS:
        if n in pocketed:
            st = BallState.POCKETED
        elif n in off:
            st = BallState.OFF_TABLE
        else:
            st = BallState.ON_TABLE
        balls.append(Ball(n, np.array([10.0 + n, 25.0]), state=st))
    return TableState(balls)


def make_result(
    pocketed=(), first_contact=None, cushions_after_contact=2,
    cue_scratched=False, balls_off_table=(), table=None,
) -> ShotResult:
    return ShotResult(
        events=[],
        pocketed=list(pocketed),
        first_contact=first_contact,
        cushions_after_contact=cushions_after_contact,
        cue_scratched=cue_scratched,
        balls_off_table=list(balls_off_table),
        end_state=table or build_table(set(pocketed), set(balls_off_table)),
    )


def make_state(phase, current=Player.P1, p1=Group.UNASSIGNED, p2=Group.UNASSIGNED,
               table=None) -> GameState:
    return GameState(
        table=table or build_table(),
        phase=phase,
        current=current,
        groups={Player.P1: p1, Player.P2: p2},
    )


def check(name, cond):
    assert cond, f"FAILED: {name}"
    print(f"  {name}: OK")


def main() -> int:
    gc = GameConfig()
    print("rules sanity:")

    # 1. Legal break that pockets a ball -> table open, breaker continues.
    s = make_state(Phase.BREAK)
    rules.evaluate(s, make_result(pocketed=[3], first_contact=3), gc)
    check("break+pocket -> OPEN, same player, no ball-in-hand",
          s.phase is Phase.OPEN and s.current is Player.P1 and not s.ball_in_hand)

    # 2. Legal break, nothing pocketed but enough rails -> turn passes, open.
    s = make_state(Phase.BREAK)
    rules.evaluate(s, make_result(pocketed=[], first_contact=1, cushions_after_contact=4), gc)
    check("break no-pocket 4 rails -> OPEN, turn passes",
          s.phase is Phase.OPEN and s.current is Player.P2 and not s.ball_in_hand)

    # 3. Break scratch -> opponent ball-in-hand, kitchen only.
    s = make_state(Phase.BREAK)
    rules.evaluate(s, make_result(pocketed=[0], first_contact=2, cue_scratched=True), gc)
    check("break scratch -> opponent ball-in-hand in kitchen",
          s.current is Player.P2 and s.ball_in_hand and s.kitchen_only)

    # 4. Open table: pocket a solid -> shooter=solids, opponent=stripes, continues.
    s = make_state(Phase.OPEN)
    rules.evaluate(s, make_result(pocketed=[2], first_contact=2), gc)
    check("open pocket solid -> groups assigned, PLAYING, continue",
          s.groups[Player.P1] is Group.SOLIDS and s.groups[Player.P2] is Group.STRIPES
          and s.phase is Phase.PLAYING and s.current is Player.P1)

    # 5. Normal scratch foul -> opponent ball-in-hand (anywhere).
    s = make_state(Phase.PLAYING, p1=Group.SOLIDS, p2=Group.STRIPES)
    rules.evaluate(s, make_result(pocketed=[0], first_contact=3, cue_scratched=True), gc)
    check("scratch -> opponent ball-in-hand, not kitchen",
          s.current is Player.P2 and s.ball_in_hand and not s.kitchen_only)

    # 6. Wrong ball first -> foul, turn passes with ball-in-hand.
    s = make_state(Phase.PLAYING, p1=Group.SOLIDS, p2=Group.STRIPES)
    rules.evaluate(s, make_result(pocketed=[], first_contact=10), gc)  # 10 = stripe
    check("wrong-ball-first -> foul + ball-in-hand",
          s.current is Player.P2 and s.ball_in_hand and s.foul is not None)

    # 7. Legal pocket but no own ball made -> turn passes, no ball-in-hand.
    s = make_state(Phase.PLAYING, p1=Group.SOLIDS, p2=Group.STRIPES)
    rules.evaluate(s, make_result(pocketed=[], first_contact=1), gc)
    check("legal miss -> turn passes, no ball-in-hand",
          s.current is Player.P2 and not s.ball_in_hand and s.foul is None)

    # 8. Clear group then pocket the 8 legally -> win.
    cleared = set(C.SOLID_NUMBERS)  # all solids already down before this shot
    tbl = build_table(pocketed=cleared | {C.EIGHT_NUMBER})
    s = make_state(Phase.PLAYING, p1=Group.SOLIDS, p2=Group.STRIPES,
                   table=build_table(pocketed=cleared))
    rules.evaluate(s, make_result(pocketed=[C.EIGHT_NUMBER], first_contact=C.EIGHT_NUMBER,
                                  table=tbl), gc)
    check("clear group + legal 8 -> P1 wins",
          s.phase is Phase.GAME_OVER and s.result is Result.P1_WIN)

    # 9. Pocket the 8 early -> loss.
    s = make_state(Phase.PLAYING, p1=Group.SOLIDS, p2=Group.STRIPES)
    rules.evaluate(s, make_result(pocketed=[C.EIGHT_NUMBER], first_contact=2), gc)
    check("early 8 -> P1 loses (P2 win)",
          s.phase is Phase.GAME_OVER and s.result is Result.P2_WIN)

    # 10. Scratch while pocketing the 8 (group cleared) -> loss.
    s = make_state(Phase.PLAYING, p1=Group.SOLIDS, p2=Group.STRIPES,
                   table=build_table(pocketed=cleared))
    tbl = build_table(pocketed=cleared | {C.EIGHT_NUMBER})
    rules.evaluate(s, make_result(pocketed=[C.EIGHT_NUMBER, 0], first_contact=C.EIGHT_NUMBER,
                                  cue_scratched=True, table=tbl), gc)
    check("8 + scratch -> P1 loses",
          s.phase is Phase.GAME_OVER and s.result is Result.P2_WIN)

    # 11. 8 on the break -> respotted, NOT a loss, game continues.
    s = make_state(Phase.BREAK)
    rules.evaluate(s, make_result(pocketed=[C.EIGHT_NUMBER, 5], first_contact=1), gc)
    check("8-on-break -> respot, no loss, OPEN",
          s.phase is Phase.OPEN and s.result is Result.ONGOING
          and s.table.by_number(C.EIGHT_NUMBER).state is BallState.ON_TABLE)

    print("ALL RULES CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
