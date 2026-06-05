"""Headless physics sanity checks (no pygame).

Run: ``python -m pool.tools.sanity_physics``

Validates the invariants the RL future depends on: balls always come to rest,
collisions behave (head-on velocity swap with e=1), cushions damp, fast shots
don't tunnel off the table, and the simulation is deterministic.
"""

from __future__ import annotations

import math

import numpy as np

from pool.engine import constants as C
from pool.engine import physics
from pool.engine.config import PhysicsConfig
from pool.engine.game import PoolGame
from pool.engine.state import Ball, BallState, ShotAction, TableState


def _ball(num, x, y, vx=0.0, vy=0.0):
    return Ball(num, np.array([x, y], float), np.array([vx, vy], float))


def _speed(b):
    return math.hypot(*b.vel)


def check_rest_and_no_tunnel():
    """A full-power break must come to rest with no ball lost off the table."""
    game = PoolGame(seed=7)
    result, _ = game.apply_shot(ShotAction(angle=0.0, power=1.0), record_frames=False)
    # Every non-pocketed ball is on the table and at rest.
    for b in result.end_state.balls:
        if b.state is BallState.ON_TABLE:
            assert _speed(b) < 1e-6, f"ball {b.number} not at rest: {_speed(b)}"
            assert -C.OFF_TABLE_MARGIN <= b.pos[0] <= C.TABLE_LENGTH + C.OFF_TABLE_MARGIN
    off = [n for n in result.balls_off_table]
    assert off == [], f"balls tunneled off the table on the break: {off}"
    print(f"  rest+no-tunnel: OK (pocketed on break: {result.pocketed})")


def check_determinism():
    """Same seed + action -> identical end state (position hash)."""
    def run():
        g = PoolGame(seed=123)
        r, _ = g.apply_shot(ShotAction(angle=0.13, power=0.95), record_frames=False)
        return np.array([b.pos for b in r.end_state.balls])

    a, b = run(), run()
    assert np.array_equal(a, b), "non-deterministic end state for identical input"
    print("  determinism: OK")


def check_head_on_swap():
    """With e_ball=1 and no friction, a head-on hit swaps velocities."""
    pcfg = PhysicsConfig(
        e_ball=1.0, roll_decel=0.0, linear_drag=0.0, rest_speed=0.0,
        rest_kinetic_energy=0.0, max_sim_seconds=0.4,
    )
    table = TableState([
        _ball(0, 30.0, 25.0, vx=100.0),
        _ball(1, 30.0 + C.BALL_DIAMETER + 5.0, 25.0),
    ])
    physics.simulate(table, pcfg, record_frames=False)
    cue, one = table.by_number(0), table.by_number(1)
    assert cue.vel[0] < 1.0, f"cue should stop after head-on, vx={cue.vel[0]}"
    assert one.vel[0] > 95.0, f"object should carry the speed, vx={one.vel[0]}"
    print(f"  head-on swap: OK (cue vx={cue.vel[0]:.2f}, one vx={one.vel[0]:.2f})")


def check_cushion_damp():
    """A ball bouncing off a rail loses speed (e_cushion < 1), ignoring friction."""
    pcfg = PhysicsConfig(
        roll_decel=0.0, linear_drag=0.0, rest_speed=0.0, rest_kinetic_energy=0.0,
        max_sim_seconds=0.6,
    )
    table = TableState([_ball(0, 30.0, 10.0, vy=-80.0)])  # drive into a flat bottom-rail segment
    physics.simulate(table, pcfg, record_frames=False)
    sp = _speed(table.by_number(0))
    assert sp < 80.0, f"cushion did not damp: {sp}"
    assert sp > 80.0 * pcfg.e_cushion - 1.0, f"cushion damped too much: {sp}"
    print(f"  cushion damp: OK (speed {80.0} -> {sp:.2f}, e={pcfg.e_cushion})")


def check_travel_distance():
    """Calibration: a hard (no-rail) shot's stopping distance is ~1+ table length."""
    pcfg = PhysicsConfig()
    # Roll along the table mid-line (y=25 avoids the side pockets at x=50) at a
    # high-but-not-full power that stops before the far rail (clean read, no bounce).
    table = TableState([_ball(0, 10.0, 25.0, vx=0.85 * pcfg.max_shot_speed)])
    physics.simulate(table, pcfg, record_frames=False)
    b = table.by_number(0)
    dist = b.pos[0] - 10.0
    bounced = b.pos[0] >= C.TABLE_LENGTH - C.BALL_RADIUS - 0.5
    print(f"  stopping distance @ 0.85 power: {dist:.1f} table units (bounced={bounced})")
    assert not bounced, "test shot hit the far rail; lower the power"
    assert dist > C.TABLE_LENGTH * 0.4, "shot suspiciously short — recalibrate friction"


def main() -> int:
    print("physics sanity:")
    check_rest_and_no_tunnel()
    check_determinism()
    check_head_on_swap()
    check_cushion_damp()
    check_travel_distance()
    print("ALL PHYSICS CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
