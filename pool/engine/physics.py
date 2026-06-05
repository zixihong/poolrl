"""Deterministic 2D pool physics.

Equal-radius, equal-mass circles on a top-down table. The simulator advances a
table to rest using a fixed base timestep that is sub-stepped so no ball ever
travels more than a fraction of its radius per integration step (anti-tunneling).
Collisions are resolved pairwise in a fixed (ball-index) order so a given
(table, action, seed) always produces an identical result.

This module is pure numpy and has no notion of rules; it only reports physical
*events* (contacts, cushion hits, pockets, scratches). ``simulate.py`` turns an
action into the initial velocities and packages the outcome; ``rules.py`` later
interprets the events.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from pool.engine import constants as C
from pool.engine import geometry as G
from pool.engine.config import PhysicsConfig
from pool.engine.events import EventRecorder
from pool.engine.state import (
    BallState,
    EventType,
    TableState,
    group_of,
)


@dataclass
class SimOutcome:
    events: list
    pocketed: list[int]
    first_contact: int | None
    cushions_after_contact: int
    cue_scratched: bool
    balls_off_table: list[int]
    frames: list[np.ndarray]


def _apply_friction(vel: np.ndarray, spin: np.ndarray, active: np.ndarray,
                    pcfg: PhysicsConfig, h: float) -> None:
    """Decelerate moving balls; snap slow ones to rest. Mutates ``vel``/``spin``."""
    speeds = np.hypot(vel[:, 0], vel[:, 1])
    for i in np.nonzero(active)[0]:
        s = speeds[i]
        if s < pcfg.rest_speed or s < C.EPS:
            vel[i] = 0.0
            continue
        new_s = max(0.0, s - pcfg.roll_decel * h) * (1.0 - pcfg.linear_drag * h)
        vel[i] *= new_s / s
    if pcfg.enable_english:
        spin *= max(0.0, 1.0 - pcfg.spin_decay * h)


def _resolve_ball_ball(pos, vel, spin, active, numbers, pcfg, t, rec, trackers) -> None:
    """Resolve all overlapping active pairs in fixed index order. Mutates arrays."""
    n = len(numbers)
    two_r = C.BALL_DIAMETER
    for i in range(n):
        if not active[i]:
            continue
        for j in range(i + 1, n):
            if not active[j]:
                continue
            d = pos[i] - pos[j]
            dist = math.hypot(d[0], d[1])
            if dist >= two_r or dist < C.EPS:
                continue
            nrm = d / dist
            rel = vel[i] - vel[j]
            vn = float(np.dot(rel, nrm))
            if vn < 0.0:  # approaching -> exchange impulse (equal mass)
                imp = -(1.0 + pcfg.e_ball) * vn / 2.0
                vel[i] += imp * nrm
                vel[j] -= imp * nrm
                ni, nj = int(numbers[i]), int(numbers[j])
                rec.add(EventType.BALL_BALL_HIT, t, ni, nj)
                # First time the cue ball strikes an object ball this shot.
                if not trackers["contacted"]:
                    cue_idx, obj_num = None, None
                    if ni == C.CUE_NUMBER:
                        cue_idx, obj_num = i, nj
                    elif nj == C.CUE_NUMBER:
                        cue_idx, obj_num = j, ni
                    if obj_num is not None:
                        trackers["contacted"] = True
                        trackers["first_contact"] = obj_num
                        rec.add(EventType.FIRST_CONTACT, t, C.CUE_NUMBER, obj_num)
                        _apply_cue_follow_draw(vel, spin, cue_idx, nrm, pcfg)
            # Always separate residual overlap so balls never stick together.
            overlap = two_r - dist
            if overlap > 0.0:
                shift = nrm * (overlap / 2.0)
                pos[i] += shift
                pos[j] -= shift


def _apply_cue_follow_draw(vel, spin, cue_idx, nrm, pcfg: PhysicsConfig) -> None:
    """Spin hook: top/back spin nudges the cue along the line of centers.

    Inert unless english is enabled (v1). ``spin[:,1]`` is the top(+)/back(-)
    component of the cue's contact offset.
    """
    if not pcfg.enable_english or cue_idx is None:
        return
    follow = float(spin[cue_idx][1])
    vel[cue_idx] += follow * pcfg.max_shot_speed * 0.15 * nrm


def _resolve_cushions(pos, vel, spin, active, numbers, pcfg, t, rec, trackers) -> None:
    """Bounce active balls off rail segments (radial normal handles jaws)."""
    r = C.BALL_RADIUS
    for i in np.nonzero(active)[0]:
        for cu in G.CUSHIONS:
            cp = G.closest_point_on_segment(pos[i], cu.a, cu.b)
            d = pos[i] - cp
            dist = math.hypot(d[0], d[1])
            if dist >= r:
                continue
            nrm = d / dist if dist > C.EPS else cu.normal
            vn = float(np.dot(vel[i], nrm))
            if vn < 0.0:
                vel[i] -= (1.0 + pcfg.e_cushion) * vn * nrm
                if pcfg.enable_english:  # side spin curves the rebound
                    tang = np.array([-nrm[1], nrm[0]])
                    vel[i] += float(spin[i][0]) * pcfg.max_shot_speed * 0.05 * tang
                pos[i] = cp + nrm * r  # push back to exactly touching
                rec.add(EventType.CUSHION_HIT, t, int(numbers[i]))
                if trackers["contacted"]:
                    trackers["cushions_after_contact"] += 1


def _check_pockets(pos, vel, active, states, numbers, t, rec, trackers) -> None:
    """Capture balls whose center enters a pocket; mark cue captures as scratch."""
    for i in np.nonzero(active)[0]:
        for pidx, (center, radius) in enumerate(C.POCKETS):
            if math.hypot(pos[i][0] - center[0], pos[i][1] - center[1]) < radius:
                num = int(numbers[i])
                active[i] = False
                vel[i] = 0.0
                pos[i] = center
                states[i] = BallState.POCKETED
                trackers["pocketed"].append(num)
                if num == C.CUE_NUMBER:
                    trackers["cue_scratched"] = True
                    rec.add(EventType.CUE_SCRATCH, t, num, pocket=pidx)
                else:
                    rec.add(EventType.BALL_POCKETED, t, num, pocket=pidx)
                break


def _check_off_table(pos, vel, active, states, numbers, t, rec, trackers) -> None:
    m = C.OFF_TABLE_MARGIN
    for i in np.nonzero(active)[0]:
        x, y = pos[i]
        if x < -m or x > C.TABLE_LENGTH + m or y < -m or y > C.TABLE_WIDTH + m:
            num = int(numbers[i])
            active[i] = False
            vel[i] = 0.0
            states[i] = BallState.OFF_TABLE
            trackers["balls_off_table"].append(num)
            rec.add(EventType.BALL_OFF_TABLE, t, num)


def simulate(table: TableState, pcfg: PhysicsConfig, record_frames: bool) -> SimOutcome:
    """Advance ``table`` (mutated in place) to rest. Returns the physical outcome."""
    balls = table.balls
    n = len(balls)
    pos = np.array([b.pos for b in balls], dtype=float)
    vel = np.array([b.vel for b in balls], dtype=float)
    spin = np.array([b.spin for b in balls], dtype=float)
    numbers = np.array([b.number for b in balls], dtype=int)
    states = [b.state for b in balls]
    active = np.array([s is BallState.ON_TABLE for s in states], dtype=bool)

    rec = EventRecorder()
    trackers = {
        "contacted": False,
        "first_contact": None,
        "cushions_after_contact": 0,
        "pocketed": [],
        "cue_scratched": False,
        "balls_off_table": [],
    }

    frames: list[np.ndarray] = []

    def snapshot() -> None:
        frame = pos.copy()
        frame[~active] = np.nan  # pocketed/off balls vanish from the animation
        frames.append(frame)

    if record_frames:
        snapshot()

    t = 0.0
    max_travel = pcfg.max_travel_frac * C.BALL_RADIUS
    guard = 0
    max_outer = int(pcfg.max_sim_seconds / pcfg.dt) + 1
    while guard < max_outer:
        guard += 1
        speeds = np.hypot(vel[:, 0], vel[:, 1])
        max_speed = float(speeds[active].max()) if active.any() else 0.0
        if max_speed < pcfg.rest_speed:
            vel[active] = 0.0
            break

        n_sub = max(1, math.ceil(max_speed * pcfg.dt / max_travel))
        h = pcfg.dt / n_sub
        for _ in range(n_sub):
            _apply_friction(vel, spin, active, pcfg, h)
            pos[active] += vel[active] * h
            _resolve_ball_ball(pos, vel, spin, active, numbers, pcfg, t, rec, trackers)
            _resolve_cushions(pos, vel, spin, active, numbers, pcfg, t, rec, trackers)
            _check_pockets(pos, vel, active, states, numbers, t, rec, trackers)
            _check_off_table(pos, vel, active, states, numbers, t, rec, trackers)
            t += h

        if record_frames:
            snapshot()

    rec.add(EventType.REST, t, C.CUE_NUMBER)

    # Write the resting state back onto the table's balls.
    for i, b in enumerate(balls):
        b.pos = pos[i].copy()
        b.vel = vel[i].copy()
        b.spin = spin[i].copy()
        b.state = states[i]

    return SimOutcome(
        events=rec.events,
        pocketed=list(trackers["pocketed"]),
        first_contact=trackers["first_contact"],
        cushions_after_contact=int(trackers["cushions_after_contact"]),
        cue_scratched=bool(trackers["cue_scratched"]),
        balls_off_table=list(trackers["balls_off_table"]),
        frames=frames,
    )


__all__ = ["simulate", "SimOutcome", "group_of"]
