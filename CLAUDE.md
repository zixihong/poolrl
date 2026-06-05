# CLAUDE.md

Project memory for Claude Code. Read this fully before working in this repo.

## What we're building

A **GamePigeon-style 8-ball pool game in Python**, built as the foundation for a
**reinforcement-learning environment** that trains an agent to play pool. Two
deliverables, in order:

1. **(done)** A fully accurate, human-playable pool game in the browser —
   correct physics, full 8-ball rules, GamePigeon-like visuals, mouse controls.
2. **(next)** A Gymnasium RL environment wrapping the same engine, plus a trained
   agent.

This repo previously held an unrelated word-game project; it was fully removed in
the pivot to pool. The Python engine + API live under `pool/`; the web UI is `web/`.

## Architecture — the load-bearing decision

**The physics engine is Python; the UI is a Next.js app that talks to it over an
API. One physics source, shared by the game and the RL env — no duplication.**

- `pool/engine/` is **numpy-only, deterministic (seedable), and has zero UI/web
  dependencies.** The RL env imports *only* this. A test
  (`tests/test_engine_no_pygame.py`) fails the build if the engine imports a UI lib.
- `pool/server/` is a **FastAPI** app wrapping the engine: it creates games, runs
  shots, and returns animation frames + new state as JSON. In-memory game store.
- `web/` is a **Next.js (App Router, TypeScript) + HTML canvas** front-end. It
  renders and handles input but computes **no physics** — every shot is sent to the
  API and the returned `frames` are animated. (The aim *preview* line is geometry-
  only, ported in `web/lib/geometry.ts`, and uses constants from `/api/config`.)

**One shared seam:** `PoolGame.apply_shot(action, record_frames=...)` in
`pool/engine/game.py`. The API's `/shot` endpoint and the future RL `step()` both
call it. It runs `simulate_shot()` (pure physics → `ShotResult` of events) then
`rules.evaluate()` (events → updated `GameState`). Physics is never duplicated.

> **Why not reimplement physics in TS?** Then the agent would train on different
> dynamics than you play. The API approach keeps the browser a pure renderer.

## Module map (`pool/`)

```
engine/            headless, numpy only, deterministic
  constants.py     table geometry, ball sizing, pockets — single source of truth (table units, not pixels)
  geometry.py      vector/segment math; builds cushion segments (with pocket-mouth gaps)
  config.py        GameConfig (rule flags) + PhysicsConfig (tunables), frozen
  state.py         dataclasses + enums: Ball, TableState, ShotAction, Event, ShotResult, GameState
  rack.py          legal triangle rack (seeded) + kitchen cue placement
  events.py        EventRecorder used during a shot
  physics.py       integration loop, collisions, friction, pockets, substepping  <- hardest code
  simulate.py      simulate_shot(...) -> ShotResult   (pure physics, no rules)
  rules.py         evaluate(state, result, cfg) -> state'   (8-ball rules, pure)
  game.py          PoolGame facade: reset / legal_action / apply_shot / current_legal_targets
server/            FastAPI app (depends on engine; no UI logic)
  serialize.py     engine objects -> JSON (state, shot frames, config geometry)
  store.py         in-memory game store keyed by id (Redis later, same interface)
  app.py           endpoints: /api/config, /api/games[/{id}][/shot|/reset|/placement]
tools/             headless scripts: sanity_physics, sanity_rules, selfplay, bench
tests/             pytest (incl. the no-UI import guard + API smoke tests)
```

```
web/               Next.js (App Router, TypeScript) + HTML canvas front-end
  app/             layout.tsx, page.tsx, globals.css
  lib/api.ts       typed client for the FastAPI endpoints
  lib/theme.ts     the ONLY table-units->pixels mapping + palette (mirrors engine values)
  lib/geometry.ts  aim-preview trace (cushion reflections + ghost ball), geometry only
  components/PoolTable.tsx   canvas render + input + animation loop (place/aim/animate/over)
```

## Decisions already made (don't relitigate without reason)

1. **Engine is deterministic code; physics is custom numpy** (no pymunk). Same
   (table, action, seed) → identical result. Collisions resolve in fixed index
   order; only the rack uses the seeded RNG.
2. **Engine must stay UI-free** (RL imports it headless; no pygame, no web deps).
   Enforced by `tests/test_engine_no_pygame.py`.
3. **All engine math is in abstract "table units"** (table is 100×50). Only the
   front-end (`web/lib/theme.ts`) maps table units → pixels.
6. **The browser computes no physics.** Shots go to the API; only the aim *preview*
   line is duplicated client-side (pure geometry, not dynamics).
4. **Rules are a pure function over physics events**, never entangled with the
   sim loop. Test them by hand-building `ShotResult`s.
5. **Spin/english is wired but inert in v1** (`PhysicsConfig.enable_english=False`).
   The two hook functions (`_apply_cue_follow_draw`, side-spin in the cushion
   resolver) exist; enabling is a config flip, not a refactor.

## GamePigeon 8-ball rules (ground truth, as implemented)

- 15 object balls (1–7 solids, 9–15 stripes, 8 black) + cue. Break from the kitchen.
- Table is **OPEN** after the break; group is set by the **first ball legally
  pocketed AFTER the break** (balls made on the break don't assign a group).
- Pocket a ball on a legal shot → shoot again; otherwise turn passes.
- **Fouls → opponent ball-in-hand:** scratch (cue pocketed), cue off table, no
  contact, wrong-group-first once assigned.
- **Instant loss:** 8 pocketed early, scratch/foul while pocketing the 8, or 8
  knocked off the table. **Win:** clear your group, then legally pocket the 8.
- **8 on the break** is respotted (not a loss). Break scratch → opponent
  ball-in-hand behind the head string.
- Config flags (default off, GamePigeon-ambiguous): `call_pocket_on_8`,
  `no_rail_foul`. See `GameConfig`.

## Known issues / next steps

- **Playable web game done:** FastAPI backend + Next.js/canvas front-end (mouse
  aim, drag-power, spin, ball-in-hand, shot animation, aim guideline with
  reflections + ghost ball, HUD, win/loss). The old pygame UI was removed.
- **Next: the Gymnasium RL env** over `PoolGame.apply_shot(...)`. See PLAN.md.
- **RL throughput:** the self-play bench runs ~30 shots/sec. Fine for humans, slow
  for RL. The per-substep Python loops in `physics.py` are the bottleneck;
  vectorize when we start the RL phase. Not a correctness issue.
- The random self-play policy in `tools/selfplay.py` is intentionally weak (it
  exists to drive games headlessly for the bench/tests, not to play well).

## How to run

Two processes: the Python API and the Next.js dev server.

```bash
# 1) Backend (terminal A)
python -m venv .venv && source .venv/bin/activate
pip install -r pool/requirements.txt          # numpy + fastapi + uvicorn
uvicorn pool.server.app:app --reload --port 8000

# 2) Front-end (terminal B)
cd web && npm install && npm run dev           # http://localhost:3000
# (set NEXT_PUBLIC_API_BASE if the API isn't on http://localhost:8000)
```

Headless validation (no servers needed):

```bash
python -m pool.tools.sanity_physics
python -m pool.tools.sanity_rules
python -m pool.tools.bench 20
pytest pool/tests
```

## Conventions / guardrails

- Never import a UI lib (pygame, web, etc.) from `pool/engine/`. Never put pixel
  units in the engine — table units only.
- Keep physics deterministic: no `Math.random`-style nondeterminism, no set
  ordering affecting results; thread the seeded `np.random.Generator`.
- The browser never simulates physics; it calls the API. Keep the wire format in
  `pool/server/serialize.py` and its TS mirror in `web/lib/api.ts` in sync.
- Two-phase rules evaluation: detect fouls first, resolve 8-ball game-enders
  before continue/turn-pass logic (order matters — see `rules.evaluate`).
- Add a sanity/pytest check for any new physics or rules behavior; validate
  headlessly first.
