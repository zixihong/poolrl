"""Vector / segment / circle geometry helpers and the table's collision shapes.

Pure numpy, no state. Both the physics simulator and the UI aim-assist build on
these. Cushions are modeled as finite line segments with gaps at the six pocket
mouths, so a ball can fall into a pocket instead of bouncing off a continuous
wall.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from pool.engine import constants as C


def norm(v: np.ndarray) -> float:
    return float(np.hypot(v[0], v[1]))


def normalize(v: np.ndarray) -> np.ndarray:
    n = norm(v)
    if n < C.EPS:
        return np.zeros(2)
    return v / n


def reflect(v: np.ndarray, n: np.ndarray) -> np.ndarray:
    """Reflect velocity ``v`` about a unit normal ``n``."""
    return v - 2.0 * float(np.dot(v, n)) * n


def closest_point_on_segment(p: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Closest point to ``p`` on segment a->b (clamped to the endpoints)."""
    ab = b - a
    denom = float(np.dot(ab, ab))
    if denom < C.EPS:
        return a.copy()
    t = float(np.dot(p - a, ab)) / denom
    t = min(1.0, max(0.0, t))
    return a + t * ab


@dataclass(frozen=True)
class Cushion:
    """A straight rail segment with an inward unit normal (for flat reflection)."""

    a: np.ndarray
    b: np.ndarray
    normal: np.ndarray


def _build_cushions() -> list[Cushion]:
    L, W = C.TABLE_LENGTH, C.TABLE_WIDTH
    cm, sm = C.CORNER_MOUTH, C.SIDE_MOUTH
    hx = 0.5 * L
    segs = [
        # bottom rail (y=0), inward normal +y, split by the bottom side pocket
        (np.array([cm, 0.0]), np.array([hx - sm, 0.0]), np.array([0.0, 1.0])),
        (np.array([hx + sm, 0.0]), np.array([L - cm, 0.0]), np.array([0.0, 1.0])),
        # top rail (y=W), inward normal -y, split by the top side pocket
        (np.array([cm, W]), np.array([hx - sm, W]), np.array([0.0, -1.0])),
        (np.array([hx + sm, W]), np.array([L - cm, W]), np.array([0.0, -1.0])),
        # left rail (x=0), inward normal +x
        (np.array([0.0, cm]), np.array([0.0, W - cm]), np.array([1.0, 0.0])),
        # right rail (x=L), inward normal -x
        (np.array([L, cm]), np.array([L, W - cm]), np.array([-1.0, 0.0])),
    ]
    return [Cushion(a, b, n) for a, b, n in segs]


CUSHIONS: list[Cushion] = _build_cushions()


def point_in_kitchen(p: np.ndarray) -> bool:
    """True if ``p`` is behind the head string (the break/scratch placement zone).

    On-the-line placement counts as legal (the usual convention).
    """
    return float(p[0]) <= C.HEAD_STRING_X + C.EPS


def point_on_table(p: np.ndarray, radius: float = C.BALL_RADIUS) -> bool:
    """True if a ball of ``radius`` centered at ``p`` fits within the cushions."""
    return (
        radius <= p[0] <= C.TABLE_LENGTH - radius
        and radius <= p[1] <= C.TABLE_WIDTH - radius
    )
