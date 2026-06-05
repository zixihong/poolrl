"""Physics invariants (pytest wrapper around the headless sanity checks)."""

import numpy as np

from pool.engine import constants as C
from pool.engine import physics
from pool.engine.config import PhysicsConfig
from pool.engine.game import PoolGame
from pool.engine.state import Ball, BallState, ShotAction, TableState
from pool.tools import sanity_physics


def test_sanity_suite_passes():
    assert sanity_physics.main() == 0


def test_determinism_hash():
    def run():
        g = PoolGame(seed=42)
        r, _ = g.apply_shot(ShotAction(angle=0.2, power=0.9), record_frames=False)
        return np.array([b.pos for b in r.end_state.balls])

    assert np.array_equal(run(), run())


def test_all_balls_rest_after_break():
    g = PoolGame(seed=3)
    r, _ = g.apply_shot(ShotAction(angle=0.0, power=1.0), record_frames=False)
    for b in r.end_state.balls:
        if b.state is BallState.ON_TABLE:
            assert np.hypot(*b.vel) < 1e-6


def test_head_on_velocity_swap():
    pcfg = PhysicsConfig(e_ball=1.0, roll_decel=0.0, linear_drag=0.0, rest_speed=0.0,
                         max_sim_seconds=0.4)
    t = TableState([
        Ball(0, np.array([30.0, 25.0]), np.array([100.0, 0.0])),
        Ball(1, np.array([42.0, 25.0])),
    ])
    physics.simulate(t, pcfg, record_frames=False)
    assert t.by_number(0).vel[0] < 1.0
    assert t.by_number(1).vel[0] > 95.0


def test_frames_recorded_when_requested():
    g = PoolGame(seed=5)
    r, _ = g.apply_shot(ShotAction(angle=0.1, power=0.7), record_frames=True)
    assert len(r.frames) > 1
    assert r.frames[0].shape == (len(r.end_state.balls), 2)
