# PLAN.md — Pool game + RL environment

Phased build. Each phase is independently testable; the engine is validated
headlessly before any pygame work.

## Status

| Phase | What | State |
|------|------|-------|
| P0 | Scaffold: package, constants, geometry, state, config | ✅ done |
| P1 | Physics core (`physics.py`, `simulate.py`) + `sanity_physics` | ✅ done |
| P2 | Rack + events wired into `simulate_shot` | ✅ done |
| P3 | Rules state machine + `PoolGame` facade + `sanity_rules` | ✅ done |
| P4 | Headless self-play + bench + pytest suite | ✅ done |
| P5 | pygame rendering + input (playable game) | ▶ next |
| P6 | Aim guideline (reflections + ghost ball) + HUD/polish | pending |
| P7 | Gymnasium RL env; enable english; physics speedup; 8-ball+ | deferred |

## P5 — pygame UI (next)

Build `pool/ui/`:
- `theme.py` — table-units→pixels scale, colors, fonts.
- `render.py` — green felt, wood rails + diamond sights, 6 pockets, numbered
  solid/striped balls, cue stick, HUD (turn / group / foul / ball-in-hand).
- `input_controls.py` — mouse aim (cue rotates about the cue ball), power
  (click-drag or meter), spin contact-point selector, ball-in-hand placement.
- `animate.py` — play back `ShotResult.frames` (NaN rows = pocketed/off balls).
- `app.py` — main loop / screen state machine (aim → simulate → ball-in-hand →
  game over), entry point `python -m pool.ui.app`.

Done when a human plays a full legal game start→finish.

## P6 — aim assist & polish

`ui/aim.py`: ray-cast the cue path with cushion reflections + ghost-ball target
prediction (using `engine.geometry`, NOT the simulator). HUD polish, win/loss
screen, restart.

## P7 — RL (deferred)

`PoolEnv` (Gymnasium) wrapping `PoolGame.apply_shot(record_frames=False)`:
- **Action:** continuous `[angle, power, spin_x, spin_y]` (+ cue placement when
  ball-in-hand); mask via `current_legal_targets()`.
- **Observation:** ball positions + states + whose turn / groups / ball-in-hand.
- **Reward:** shaped around legal pots / fouls / win-loss (TBD).
- Flip `enable_english=True` and fill the spin hooks.
- **Speed up physics:** vectorize the per-substep loops in `physics.py` (current
  self-play is ~30 shots/sec — too slow for training).

## Conventions

See [CLAUDE.md](CLAUDE.md). Key invariants: engine stays pygame-free and
deterministic; all engine math in table units; rules are a pure function of
physics events; add a sanity/pytest check for every new behavior.
