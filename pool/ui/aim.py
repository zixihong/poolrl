"""Aim assist: ray-cast the cue-ball path with cushion reflections and predict
the ghost-ball contact + target direction.

This is a *preview*, not the physics simulator — it uses ``engine.geometry`` and
ignores spin/throw, exactly like the in-game guideline. It stops the trace at the
first object ball the cue would strike.
"""

from __future__ import annotations

import math

import numpy as np

from pool.engine import constants as C
from pool.engine import geometry as G
from pool.engine.state import BallState

_EPS = 1e-6


def _cross(o, p) -> float:
    return float(o[0] * p[1] - o[1] * p[0])


def _nearest_ball(pos, d, table):
    """Earliest cue-center distance t to a ghost-ball contact with an object ball."""
    best_t, best_ball = None, None
    two_r = C.BALL_DIAMETER
    for b in table.balls:
        if b.is_cue or b.state is not BallState.ON_TABLE:
            continue
        f = pos - b.pos
        bq = 2.0 * float(np.dot(f, d))
        cq = float(np.dot(f, f)) - two_r * two_r
        disc = bq * bq - 4.0 * cq
        if disc < 0.0:
            continue
        t = (-bq - math.sqrt(disc)) / 2.0
        if t > _EPS and (best_t is None or t < best_t):
            best_t, best_ball = t, b
    return best_t, best_ball


def _nearest_cushion(pos, d):
    """Earliest t to a cushion (using rail segments offset inward by a radius)."""
    best_t, best_n = None, None
    r = C.BALL_RADIUS
    for cu in G.CUSHIONS:
        if float(np.dot(d, cu.normal)) >= 0.0:  # not approaching this rail
            continue
        a = cu.a + cu.normal * r
        b = cu.b + cu.normal * r
        s = b - a
        rxs = _cross(d, s)
        if abs(rxs) < _EPS:
            continue
        ap = a - pos
        t = _cross(ap, s) / rxs
        u = _cross(ap, d) / rxs
        if t > _EPS and -0.01 <= u <= 1.01 and (best_t is None or t < best_t):
            best_t, best_n = t, cu.normal
    return best_t, best_n


def trace(table, cue_pos, angle, max_bounces: int = 3):
    """Return (polyline_points, ghost_pos_or_None, target_dir_or_None)."""
    d = np.array([math.cos(angle), math.sin(angle)], dtype=float)
    pos = np.array(cue_pos, dtype=float)
    pts = [pos.copy()]
    ghost = None
    tdir = None

    for _ in range(max_bounces + 1):
        tb, ball = _nearest_ball(pos, d, table)
        tc, normal = _nearest_cushion(pos, d)
        if tb is not None and (tc is None or tb <= tc):
            ghost = pos + d * tb
            pts.append(ghost.copy())
            tdir = G.normalize(ball.pos - ghost)
            break
        if tc is not None:
            hit = pos + d * tc
            pts.append(hit.copy())
            d = G.reflect(d, normal)
            pos = hit + d * 1e-3
        else:
            pts.append(pos + d * C.TABLE_LENGTH)
            break
    return pts, ghost, tdir
