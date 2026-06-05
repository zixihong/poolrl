"""Colors, sizing, and the table-units <-> pixels mapping.

This is the ONLY place that knows about pixels. The engine works purely in table
units; everything drawn on screen passes through :func:`to_px`.
"""

from __future__ import annotations

import numpy as np

from pool.engine import constants as C

# --- layout ------------------------------------------------------------------
SCALE = 9.0  # pixels per table unit -> 900 x 450 playing surface
RAIL = 46  # wood rail thickness around the playing surface (px)
HUD_H = 70  # bottom strip for turn/score text (px)

PLAY_W = int(C.TABLE_LENGTH * SCALE)
PLAY_H = int(C.TABLE_WIDTH * SCALE)
WINDOW_W = PLAY_W + 2 * RAIL
WINDOW_H = PLAY_H + 2 * RAIL + HUD_H

BALL_PX = C.BALL_RADIUS * SCALE

# --- palette -----------------------------------------------------------------
FELT = (34, 116, 60)
FELT_DARK = (28, 100, 51)
RAIL_WOOD = (88, 54, 28)
RAIL_WOOD_LIGHT = (110, 70, 38)
POCKET = (12, 12, 12)
POCKET_RIM = (60, 60, 60)
DIAMOND = (224, 214, 188)
CUE_WHITE = (244, 240, 230)
LINE_WHITE = (255, 255, 255)
GHOST = (255, 255, 255)
AIM_LINE = (255, 255, 255)
TARGET_LINE = (255, 214, 90)
TEXT = (236, 236, 236)
TEXT_DIM = (170, 170, 170)
POWER_BG = (40, 40, 40)
POWER_FG = (235, 196, 60)
SHADOW = (0, 0, 0)

# Standard pool ball hues (solids 1-7; stripes 9-15 reuse 1-7's hue on white).
_HUES = {
    1: (240, 200, 0),    # yellow
    2: (28, 70, 175),    # blue
    3: (205, 35, 35),    # red
    4: (110, 40, 150),   # purple
    5: (240, 120, 20),   # orange
    6: (20, 120, 60),    # green
    7: (130, 35, 35),    # maroon
}


def ball_face_color(number: int) -> tuple[int, int, int]:
    if number == C.CUE_NUMBER:
        return CUE_WHITE
    if number == C.EIGHT_NUMBER:
        return (20, 20, 20)
    if number in _HUES:
        return _HUES[number]
    return _HUES[number - 8]  # stripe: same hue as its solid counterpart


def is_stripe(number: int) -> bool:
    return number in C.STRIPE_NUMBERS


def to_px(p) -> tuple[int, int]:
    """Table-unit point -> screen pixel (origin at the playing-surface corner)."""
    x = RAIL + float(p[0]) * SCALE
    y = RAIL + float(p[1]) * SCALE
    return int(round(x)), int(round(y))


def to_table(px: tuple[float, float]) -> np.ndarray:
    """Screen pixel -> table-unit point (inverse of :func:`to_px`)."""
    x = (px[0] - RAIL) / SCALE
    y = (px[1] - RAIL) / SCALE
    return np.array([x, y], dtype=float)


def px_len(units: float) -> float:
    return units * SCALE
