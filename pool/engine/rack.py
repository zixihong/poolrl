"""Build the opening table: a legal triangle rack + cue ball in the kitchen.

The rack apex sits on the foot spot pointing at the breaker. Constraints (8-ball
in the center of the third row, the two back corners being one solid and one
stripe) are enforced; everything else is filled from a seeded shuffle so the
rack varies between games but is reproducible from the seed.
"""

from __future__ import annotations

import numpy as np

from pool.engine import constants as C
from pool.engine.state import Ball, BallState, TableState


def _triangle_slots() -> list[np.ndarray]:
    """Return the 15 rack positions in (row, index) order, apex first.

    Apex is on the foot spot; rows recede toward the foot rail (+x).
    """
    slots: list[np.ndarray] = []
    fx, fy = float(C.FOOT_SPOT[0]), float(C.FOOT_SPOT[1])
    for row in range(5):
        x = fx + row * C.RACK_ROW_DX
        for k in range(row + 1):
            y = fy + (k - row / 2.0) * C.BALL_DIAMETER
            slots.append(np.array([x, y]))
    return slots


# Slot ordering produced above (flattened):
#   0:(0,0) 1:(1,0) 2:(1,1) 3:(2,0) 4:(2,1) 5:(2,2)
#   6:(3,0) 7:(3,1) 8:(3,2) 9:(3,3) 10:(4,0) 11:(4,1) 12:(4,2) 13:(4,3) 14:(4,4)
_CENTER_SLOT = 4  # center of the third row -> the eight ball
_BACK_CORNERS = (10, 14)  # must be one solid + one stripe


def build_rack(
    rng: np.random.Generator,
    jitter: float = 0.0,
    cue_pos: tuple[float, float] | None = None,
) -> TableState:
    """Construct the initial :class:`TableState`.

    Parameters
    ----------
    rng : seeded generator used for ball assignment and optional position jitter.
    jitter : max positional jitter per ball (table units); 0 for a perfect rack.
    cue_pos : cue ball placement; defaults to the head spot for a center break.
    """
    slots = _triangle_slots()

    solids = list(C.SOLID_NUMBERS)
    stripes = list(C.STRIPE_NUMBERS)
    rng.shuffle(solids)
    rng.shuffle(stripes)

    # Back corners: one solid, one stripe (order randomized).
    corner_solid, corner_stripe = solids.pop(), stripes.pop()
    corners = [corner_solid, corner_stripe]
    rng.shuffle(corners)

    # Remaining 12 object balls (excluding the 8) fill the other slots.
    remaining = solids + stripes
    rng.shuffle(remaining)

    assignment: dict[int, int] = {_CENTER_SLOT: C.EIGHT_NUMBER}
    assignment[_BACK_CORNERS[0]] = corners[0]
    assignment[_BACK_CORNERS[1]] = corners[1]
    free_slots = [
        i for i in range(15) if i != _CENTER_SLOT and i not in _BACK_CORNERS
    ]
    for slot, number in zip(free_slots, remaining):
        assignment[slot] = number

    balls: list[Ball] = []
    for slot_idx, number in sorted(assignment.items()):
        pos = slots[slot_idx].astype(float)
        if jitter > 0.0:
            pos = pos + rng.uniform(-jitter, jitter, size=2)
        balls.append(Ball(number=number, pos=pos, state=BallState.ON_TABLE))

    cue = np.array(cue_pos, dtype=float) if cue_pos is not None else C.HEAD_SPOT.astype(float)
    balls.append(Ball(number=C.CUE_NUMBER, pos=cue, state=BallState.ON_TABLE))

    # Keep balls ordered by number for stable, deterministic iteration.
    balls.sort(key=lambda b: b.number)
    return TableState(balls)
