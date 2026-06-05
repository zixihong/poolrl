"""Turn a :class:`ShotAction` into a launched cue ball, simulate to rest, and
package the physical outcome as a :class:`ShotResult`.

This is the single deterministic "apply an action, run the shot" entry point
shared by the human game loop (``record_frames=True`` for animation) and the
future RL environment (``record_frames=False`` for speed). It knows physics but
not rules.
"""

from __future__ import annotations

import math

import numpy as np

from pool.engine import constants as C
from pool.engine import physics
from pool.engine.config import PhysicsConfig
from pool.engine.state import ShotAction, ShotResult, TableState


def simulate_shot(
    table: TableState,
    action: ShotAction,
    pcfg: PhysicsConfig,
    record_frames: bool = False,
) -> ShotResult:
    """Simulate ``action`` on a *copy* of ``table``; return the resulting state.

    The input ``table`` is not mutated. ``action.cue_ball_pos`` (if given) places
    the cue ball before the shot (break / ball-in-hand). Power maps linearly to
    launch speed via ``pcfg.max_shot_speed``.
    """
    work = table.copy()
    cue = work.cue()

    if action.cue_ball_pos is not None:
        cue.pos = np.array(action.cue_ball_pos, dtype=float)

    speed = max(0.0, min(1.0, action.power)) * pcfg.max_shot_speed
    cue.vel = np.array([math.cos(action.angle), math.sin(action.angle)]) * speed
    cue.spin = np.array(action.spin, dtype=float)

    outcome = physics.simulate(work, pcfg, record_frames=record_frames)

    return ShotResult(
        events=outcome.events,
        pocketed=outcome.pocketed,
        first_contact=outcome.first_contact,
        cushions_after_contact=outcome.cushions_after_contact,
        cue_scratched=outcome.cue_scratched,
        balls_off_table=outcome.balls_off_table,
        end_state=work,
        frames=outcome.frames,
    )


# Convenience for callers that want the head/foot spots without importing constants.
HEAD_SPOT = C.HEAD_SPOT
FOOT_SPOT = C.FOOT_SPOT

__all__ = ["simulate_shot", "HEAD_SPOT", "FOOT_SPOT"]
