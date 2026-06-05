"""Convert engine objects to JSON-safe dicts for the web client.

Keeps the wire format in one place. Frame rows align with ``end_state.balls``
order; a pocketed/off ball is ``null`` in that frame so the client can hide it.
"""

from __future__ import annotations

import math

from pool.engine import constants as C
from pool.engine import geometry as G
from pool.engine.state import (
    BallState,
    GameState,
    Group,
    Player,
    Result,
    ShotResult,
)


def _xy(p, ndigits: int = 4) -> list[float]:
    return [round(float(p[0]), ndigits), round(float(p[1]), ndigits)]


def config_dict() -> dict:
    """Static table geometry the client needs to render and draw the aim line."""
    return {
        "table": {"length": C.TABLE_LENGTH, "width": C.TABLE_WIDTH},
        "ball_radius": C.BALL_RADIUS,
        "head_string_x": C.HEAD_STRING_X,
        "pockets": [{"x": float(c[0]), "y": float(c[1]), "r": float(r)} for c, r in C.POCKETS],
        "cushions": [
            {
                "a": _xy(cu.a),
                "b": _xy(cu.b),
                "n": _xy(cu.normal),
            }
            for cu in G.CUSHIONS
        ],
        "solids": list(C.SOLID_NUMBERS),
        "stripes": list(C.STRIPE_NUMBERS),
        "eight": C.EIGHT_NUMBER,
        "cue": C.CUE_NUMBER,
    }


def _group_name(g: Group) -> str:
    return g.value  # "unassigned" | "solids" | "stripes"


def ball_dict(b) -> dict:
    return {
        "number": b.number,
        "x": round(float(b.pos[0]), 4),
        "y": round(float(b.pos[1]), 4),
        "state": b.state.value,
        "group": (b.group.value if b.group else None),
        "is_cue": b.is_cue,
        "is_stripe": b.number in C.STRIPE_NUMBERS,
    }


def state_dict(state: GameState) -> dict:
    return {
        "phase": state.phase.value,
        "current": state.current.value,
        "result": state.result.value,
        "groups": {
            "p1": _group_name(state.groups[Player.P1]),
            "p2": _group_name(state.groups[Player.P2]),
        },
        "ball_in_hand": state.ball_in_hand,
        "kitchen_only": state.kitchen_only,
        "foul": state.foul,
        "balls": [ball_dict(b) for b in state.table.balls],
    }


def shot_dict(result: ShotResult) -> dict:
    order = [b.number for b in result.end_state.balls]
    frames = []
    for frame in result.frames:
        row = []
        for xy in frame:
            if math.isnan(float(xy[0])):
                row.append(None)
            else:
                row.append([round(float(xy[0]), 3), round(float(xy[1]), 3)])
        frames.append(row)
    return {
        "ball_order": order,
        "frames": frames,
        "pocketed": list(result.pocketed),
        "first_contact": result.first_contact,
        "cue_scratched": result.cue_scratched,
        "balls_off_table": list(result.balls_off_table),
    }
