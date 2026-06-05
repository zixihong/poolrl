"""Rules state-machine tests (pytest wrapper + a few targeted cases)."""

from pool.engine import constants as C
from pool.engine import rules
from pool.engine.config import GameConfig
from pool.engine.state import Group, Phase, Player, Result
from pool.tools import sanity_rules


def test_sanity_suite_passes():
    assert sanity_rules.main() == 0


def test_call_pocket_on_8_miss_loses():
    """With call_pocket_on_8, sinking the 8 in the wrong pocket loses."""
    gc = GameConfig(call_pocket_on_8=True)
    cleared = set(C.SOLID_NUMBERS)
    tbl = sanity_rules.build_table(pocketed=cleared | {C.EIGHT_NUMBER})
    s = sanity_rules.make_state(Phase.PLAYING, p1=Group.SOLIDS, p2=Group.STRIPES,
                                table=sanity_rules.build_table(pocketed=cleared))
    s.called_pocket = 0  # called bottom-left...
    res = sanity_rules.make_result(pocketed=[C.EIGHT_NUMBER], first_contact=C.EIGHT_NUMBER,
                                   table=tbl)
    # ...but no BALL_POCKETED event names a pocket -> _eight_pocket returns None -> miss.
    rules.evaluate(s, res, gc)
    assert s.result is Result.P2_WIN


def test_no_rail_foul_flag():
    gc = GameConfig(no_rail_foul=True)
    s = sanity_rules.make_state(Phase.PLAYING, p1=Group.SOLIDS, p2=Group.STRIPES)
    res = sanity_rules.make_result(pocketed=[], first_contact=1, cushions_after_contact=0)
    rules.evaluate(s, res, gc)
    assert s.ball_in_hand and s.foul is not None and s.current is Player.P2


def test_no_rail_not_foul_by_default():
    gc = GameConfig()  # off by default
    s = sanity_rules.make_state(Phase.PLAYING, p1=Group.SOLIDS, p2=Group.STRIPES)
    res = sanity_rules.make_result(pocketed=[], first_contact=1, cushions_after_contact=0)
    rules.evaluate(s, res, gc)
    assert not s.ball_in_hand and s.foul is None
