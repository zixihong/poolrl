"""Tunable configuration: rule flags (GameConfig) and physics tunables.

Both are frozen dataclasses so they are hashable and safe to share. Geometry
lives in ``constants.py``; only behavior/tuning lives here.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GameConfig:
    """Rule variations. Defaults model GamePigeon 8-ball as closely as we can."""

    # The "must call the pocket on the 8" claim traces to a single AI-generated
    # blog and contradicts the actual app, so it is off by default.
    call_pocket_on_8: bool = False
    # GamePigeon's enforcement of the "drive a ball to a rail after contact"
    # foul is unclear, so it is off by default.
    no_rail_foul: bool = False
    # A legal break must contact the rack and either pocket a ball or drive at
    # least this many balls to a rail.
    legal_break_min_rails: int = 4


@dataclass(frozen=True)
class PhysicsConfig:
    """Physics tunables. Defaults are calibrated in tools/sanity_physics.py."""

    dt: float = 1.0 / 240.0  # base sim timestep (sim seconds), decoupled from rendering
    max_travel_frac: float = 0.25  # cap per-substep travel to this fraction of a radius
    max_sim_seconds: float = 30.0  # hard guard so a shot always terminates

    # Speed mapping: power in [0,1] -> launch speed (table units / sim second).
    # Tuned so a full-power break reaches the rails and scatters convincingly.
    max_shot_speed: float = 320.0

    # Friction: a constant rolling deceleration (guarantees rest) plus a small
    # linear drag term. Tuned so a hard shot travels well over a table length.
    roll_decel: float = 80.0  # table units / s^2
    linear_drag: float = 0.25  # per second
    rest_speed: float = 1.2  # below this a ball is snapped to rest
    rest_kinetic_energy: float = 1.0  # total KE below which the shot is at rest

    # Restitution.
    e_ball: float = 0.96  # ball-ball
    e_cushion: float = 0.85  # ball-cushion (rails lose energy)

    # Spin/english. v1 ships inert (stored but not applied); the hooks exist.
    enable_english: bool = False
    spin_decay: float = 3.0  # per second, when english is enabled

    # Whether to record per-frame positions for UI playback. The RL env sets
    # this False for speed.
    record_frames_default: bool = False
