"""Play back a ShotResult's recorded frames.

``ShotResult.frames`` is a list of (N,2) position snapshots aligned with
``end_state.balls`` order; a NaN row means the ball was pocketed/off by that
frame. The Animator drives a working table copy so the existing renderer can draw
each frame unchanged.
"""

from __future__ import annotations

import numpy as np

from pool.engine.state import BallState
from pool.ui import render


class Animator:
    def __init__(self, shot_result, frames_per_step: int = 1):
        self.frames = shot_result.frames
        self.numbers = [b.number for b in shot_result.end_state.balls]
        self.table = shot_result.end_state.copy()
        self.fps_step = max(1, frames_per_step)
        self.i = 0

    @property
    def done(self) -> bool:
        return self.i >= len(self.frames)

    def advance(self) -> None:
        self.i += self.fps_step

    def draw(self, surface, font) -> None:
        idx = min(self.i, len(self.frames) - 1) if self.frames else 0
        if not self.frames:
            return
        frame = self.frames[idx]
        for ball, row in zip(self.table.balls, frame):
            if np.isnan(row[0]):
                ball.state = BallState.POCKETED
            else:
                ball.state = BallState.ON_TABLE
                ball.pos = np.array(row, dtype=float)
        render.draw_balls(surface, self.table, font)
