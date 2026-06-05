# PLAN.md — Pool game + RL environment

Phased build. Each phase is independently testable; the engine is validated
headlessly before any UI work.

## Status

| Phase | What | State |
|------|------|-------|
| P0 | Scaffold: package, constants, geometry, state, config | ✅ done |
| P1 | Physics core (`physics.py`, `simulate.py`) + `sanity_physics` | ✅ done |
| P2 | Rack + events wired into `simulate_shot` | ✅ done |
| P3 | Rules state machine + `PoolGame` facade + `sanity_rules` | ✅ done |
| P4 | Headless self-play + bench + pytest suite | ✅ done |
| P5 | Playable UI + aim guideline | ✅ done (web) |
| P6 | FastAPI backend + Next.js front-end (pivoted from pygame) | ✅ done |
| P7 | Gymnasium RL env; enable english; physics speedup; 8-ball+ | ▶ next |

> Note: the UI was first built in pygame, then pivoted to a **FastAPI backend +
> Next.js/canvas front-end** so the web client and the RL env share the one Python
> physics engine. The pygame UI was removed.

## Current architecture

- `pool/engine/` — headless numpy physics + 8-ball rules (the source of truth).
- `pool/server/` — FastAPI: `/api/config`, `/api/games[/{id}][/shot|/reset|/placement]`.
- `web/` — Next.js (App Router, TS) + HTML canvas; renders, handles input, animates
  the frames the API returns. No physics in the browser (aim preview is geometry only).

## P7 — RL (next)

`PoolEnv` (Gymnasium) wrapping `PoolGame.apply_shot(record_frames=False)`:
- **Action:** continuous `[angle, power, spin_x, spin_y]` (+ cue placement when
  ball-in-hand); mask via `current_legal_targets()`.
- **Observation:** ball positions + states + whose turn / groups / ball-in-hand.
- **Reward:** shaped around legal pots / fouls / win-loss (TBD).
- Flip `enable_english=True` and fill the spin hooks.
- **Speed up physics:** vectorize the per-substep loops in `physics.py` (current
  self-play is ~30 shots/sec — too slow for training). This is the gating task.
- Optional: an `/api/games/{id}/agent_shot` endpoint so the web UI can play vs. the
  trained agent, and a watch mode to render RL episodes via the same web client.

## Conventions

See [CLAUDE.md](CLAUDE.md). Key invariants: engine stays UI-free and deterministic;
all engine math in table units; rules are a pure function of physics events; browser
computes no physics (calls the API); add a sanity/pytest check for every new behavior.
