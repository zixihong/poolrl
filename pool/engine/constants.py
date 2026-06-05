"""Single source of truth for table geometry and ball sizing.

All quantities are in abstract "table units". They are loosely modeled on a
9-foot table in inches (playing surface 100 x 50, ball radius 1.125) so the
numbers are intuitive, but the engine never assumes real-world units. The UI
layer (``pool.ui.theme``) is the only place that maps table units -> pixels.

Physics *tunables* (friction, restitution, dt, speeds) live in
``PhysicsConfig`` so they can be swapped/tuned without touching geometry; this
module holds only fixed geometry that the rules and rendering also depend on.
"""

import numpy as np

# --- Table playing surface (the rectangle bounded by the cushion noses) ------
TABLE_LENGTH = 100.0  # long axis (x)
TABLE_WIDTH = 50.0  # short axis (y); 2:1 ratio like a regulation table

# --- Balls -------------------------------------------------------------------
BALL_RADIUS = 1.125
BALL_DIAMETER = 2.0 * BALL_RADIUS

# Ball numbering convention used everywhere in the engine:
#   0        -> cue ball
#   1..7     -> solids
#   8        -> the eight ball (black)
#   9..15    -> stripes
CUE_NUMBER = 0
EIGHT_NUMBER = 8
SOLID_NUMBERS = tuple(range(1, 8))
STRIPE_NUMBERS = tuple(range(9, 16))
OBJECT_NUMBERS = SOLID_NUMBERS + (EIGHT_NUMBER,) + STRIPE_NUMBERS
ALL_NUMBERS = (CUE_NUMBER,) + OBJECT_NUMBERS

# --- Rack / spots ------------------------------------------------------------
# Foot spot: apex of the triangle rack. Head spot: where the cue ball is placed
# for a center break. The head string (kitchen line) runs across the table at
# HEAD_STRING_X; "the kitchen" is the region x < HEAD_STRING_X.
FOOT_SPOT = np.array([0.75 * TABLE_LENGTH, 0.5 * TABLE_WIDTH])
HEAD_SPOT = np.array([0.25 * TABLE_LENGTH, 0.5 * TABLE_WIDTH])
HEAD_STRING_X = 0.25 * TABLE_LENGTH

# Rack spacing: balls touch, so row-to-row spacing is the triangle height of an
# equilateral triangle with side = ball diameter.
RACK_ROW_DX = BALL_DIAMETER * np.sqrt(3.0) / 2.0
RACK_ROW_DY = BALL_RADIUS  # vertical offset between adjacent balls in a row pair

# --- Pockets -----------------------------------------------------------------
# Six pockets: 4 corners + 2 sides (mid-points of the long rails). Corner
# pockets capture more easily than side pockets, matching the GamePigeon feel.
CORNER_CAPTURE_RADIUS = BALL_RADIUS * 1.6
SIDE_CAPTURE_RADIUS = BALL_RADIUS * 1.45

# Mouth half-widths: the rail segments stop short of each pocket by this much,
# leaving a gap a ball can fall through. Corners open on two rails; sides open a
# gap centered on the mid-point of the long rail.
CORNER_MOUTH = BALL_RADIUS * 2.2
SIDE_MOUTH = BALL_RADIUS * 2.0


def _pockets():
    """Return list of (center: np.ndarray, capture_radius: float)."""
    L, W = TABLE_LENGTH, TABLE_WIDTH
    cr, sr = CORNER_CAPTURE_RADIUS, SIDE_CAPTURE_RADIUS
    return [
        (np.array([0.0, 0.0]), cr),  # bottom-left
        (np.array([L, 0.0]), cr),  # bottom-right
        (np.array([0.0, W]), cr),  # top-left
        (np.array([L, W]), cr),  # top-right
        (np.array([0.5 * L, 0.0]), sr),  # bottom-side
        (np.array([0.5 * L, W]), sr),  # top-side
    ]


POCKETS = _pockets()

# --- Numerical thresholds (geometry-level, not physics tunables) -------------
EPS = 1e-9
# A ball whose center leaves this padded bound is considered off the table.
OFF_TABLE_MARGIN = 3.0 * BALL_RADIUS
