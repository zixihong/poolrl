"""Core data model: balls, table/game state, actions, events, shot results.

All physics happens in "table units" (see ``constants.py``). Positions and
velocities are float64 numpy arrays of shape (2,). These types are shared by the
physics core, the rules engine, the UI, and the future RL environment, so they
stay deliberately plain (data + tiny helpers, no behavior).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

import numpy as np

from pool.engine import constants as C


# --------------------------------------------------------------------------- #
# Enums
# --------------------------------------------------------------------------- #
class Group(Enum):
    UNASSIGNED = "unassigned"
    SOLIDS = "solids"
    STRIPES = "stripes"


class Phase(Enum):
    BREAK = "break"  # the opening break shot is pending
    OPEN = "open"  # post-break, groups not yet assigned
    PLAYING = "playing"  # groups assigned
    GAME_OVER = "game_over"


class BallState(Enum):
    ON_TABLE = "on_table"
    POCKETED = "pocketed"
    OFF_TABLE = "off_table"


class Player(Enum):
    P1 = "p1"
    P2 = "p2"

    @property
    def other(self) -> "Player":
        return Player.P2 if self is Player.P1 else Player.P1


class Result(Enum):
    ONGOING = "ongoing"
    P1_WIN = "p1_win"
    P2_WIN = "p2_win"


class EventType(Enum):
    FIRST_CONTACT = "first_contact"  # cue's first object-ball contact this shot
    BALL_BALL_HIT = "ball_ball_hit"
    CUSHION_HIT = "cushion_hit"
    BALL_POCKETED = "ball_pocketed"
    CUE_SCRATCH = "cue_scratch"  # cue ball pocketed
    BALL_OFF_TABLE = "ball_off_table"
    REST = "rest"  # all balls have come to rest


def group_of(number: int) -> Optional[Group]:
    """Group a ball number belongs to (the 8 and cue belong to no group)."""
    if number in C.SOLID_NUMBERS:
        return Group.SOLIDS
    if number in C.STRIPE_NUMBERS:
        return Group.STRIPES
    return None


# --------------------------------------------------------------------------- #
# Ball / table
# --------------------------------------------------------------------------- #
@dataclass
class Ball:
    number: int
    pos: np.ndarray
    vel: np.ndarray = field(default_factory=lambda: np.zeros(2))
    spin: np.ndarray = field(default_factory=lambda: np.zeros(2))
    state: BallState = BallState.ON_TABLE

    @property
    def is_cue(self) -> bool:
        return self.number == C.CUE_NUMBER

    @property
    def group(self) -> Optional[Group]:
        return group_of(self.number)

    def copy(self) -> "Ball":
        return Ball(
            number=self.number,
            pos=self.pos.copy(),
            vel=self.vel.copy(),
            spin=self.spin.copy(),
            state=self.state,
        )


@dataclass
class TableState:
    balls: list[Ball]

    def by_number(self, number: int) -> Ball:
        for b in self.balls:
            if b.number == number:
                return b
        raise KeyError(f"no ball numbered {number}")

    def cue(self) -> Ball:
        return self.by_number(C.CUE_NUMBER)

    def on_table(self) -> list[Ball]:
        return [b for b in self.balls if b.state is BallState.ON_TABLE]

    def kinetic_energy(self) -> float:
        return sum(0.5 * float(np.dot(b.vel, b.vel)) for b in self.on_table())

    def numbers_on_table(self) -> set[int]:
        return {b.number for b in self.on_table()}

    def copy(self) -> "TableState":
        return TableState([b.copy() for b in self.balls])


# --------------------------------------------------------------------------- #
# Action / events / shot result
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class ShotAction:
    angle: float  # radians; direction the cue ball is launched
    power: float  # 0..1; mapped to launch speed via PhysicsConfig.max_shot_speed
    spin: tuple[float, float] = (0.0, 0.0)  # (side, top/back) contact offset in [-1,1]
    cue_ball_pos: Optional[tuple[float, float]] = None  # break / ball-in-hand placement


@dataclass
class Event:
    type: EventType
    t: float  # sim time within the shot (seconds)
    a: int  # primary ball number
    b: Optional[int] = None  # other ball number (for ball-ball)
    pocket: Optional[int] = None  # pocket index (for pocketing/scratch)


@dataclass
class ShotResult:
    events: list[Event]
    pocketed: list[int]  # object/cue ball numbers pocketed this shot, in order
    first_contact: Optional[int]  # first object ball the cue touched (None = no contact)
    cushions_after_contact: int  # rail hits (any ball) after first cue-object contact
    cue_scratched: bool
    balls_off_table: list[int]
    end_state: TableState  # resting table after the shot
    frames: list[np.ndarray] = field(default_factory=list)  # optional (N,2) snapshots for UI


# --------------------------------------------------------------------------- #
# Game state
# --------------------------------------------------------------------------- #
@dataclass
class GameState:
    table: TableState
    phase: Phase
    current: Player
    groups: dict[Player, Group]
    ball_in_hand: bool = False
    kitchen_only: bool = False  # placement restricted to behind the head string
    result: Result = Result.ONGOING
    foul: Optional[str] = None  # human-readable reason for the last foul (HUD)
    called_pocket: Optional[int] = None  # for call_pocket_on_8 rule

    def group_for(self, player: Player) -> Group:
        return self.groups[player]
