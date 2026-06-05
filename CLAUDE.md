# CLAUDE.md

Project memory for Claude Code. Read this fully before working in this repo.

## What we're building

A **GamePigeon-style 8-ball pool game in Python**, built as the foundation for a
**reinforcement-learning environment** that trains an agent to play pool. Two
deliverables, in order:

1. **(in progress)** A fully accurate, human-playable pool game on the computer —
   correct physics, full 8-ball rules, GamePigeon-like visuals, mouse controls.
2. **(later)** A Gymnasium RL environment wrapping the same engine, plus a trained
   agent.

This repo previously held an unrelated word-game project; it was fully removed in
the pivot to pool. Everything lives under `pool/`.

## Architecture — the load-bearing decision

**Hard split between a headless engine and the pygame UI.**

- `pool/engine/` is **numpy-only and imports no pygame and nothing from `pool/ui/`.**
  It is deterministic (seedable) and runnable with no display. The future RL env
  imports *only* this package. A test (`tests/test_engine_no_pygame.py`) fails the
  build if anything in `engine/` pulls in pygame.
- `pool/ui/` is the pygame presentation/input layer (rendering, mouse aim, power,
  animation). It depends on the engine, never the reverse.

**One shared seam:** `PoolGame.apply_shot(action, record_frames=...)` in
`pool/engine/game.py`. Both the human loop and the future RL `step()` call it.
It runs `simulate_shot()` (pure physics → `ShotResult` of events) then
`rules.evaluate()` (events → updated `GameState`). Physics is never duplicated.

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
ui/                pygame (rendering + input) — playable: `python -m pool.ui.app`
  theme.py         the ONLY table-units->pixels mapping + palette
  render.py        table, balls (solids/stripes), pockets, diamonds, cue, HUD
  aim.py           predictive guideline: cushion reflections + ghost ball (geometry, not the sim)
  animate.py       plays back ShotResult.frames
  app.py           main loop + screen state machine (place/aim/animate/over)
tools/             headless scripts: sanity_physics, sanity_rules, selfplay, bench
tests/             pytest (incl. the no-pygame import guard)
```

## Decisions already made (don't relitigate without reason)

1. **Engine is deterministic code; physics is custom numpy** (no pymunk). Same
   (table, action, seed) → identical result. Collisions resolve in fixed index
   order; only the rack uses the seeded RNG.
2. **Engine must stay pygame-free** (RL imports it headless). Enforced by a test.
3. **All engine math is in abstract "table units"** (table is 100×50). Only
   `pool/ui/theme.py` maps table units → pixels.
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

- **P5/P6 done:** `pool/ui/` is a complete, playable pygame game (mouse aim,
  drag-power, spin, ball-in-hand, animation, aim guideline with reflections +
  ghost ball, HUD, win/loss screen). Run `python -m pool.ui.app`.
- **Next: P7 — the Gymnasium RL env** over `PoolGame.apply_shot(...)`. See PLAN.md.
- **RL throughput:** the self-play bench runs ~30 shots/sec. Fine for humans, slow
  for RL. The per-substep Python loops in `physics.py` are the bottleneck;
  vectorize when we start the RL phase (P7). Not a correctness issue.
- The random self-play policy in `tools/selfplay.py` is intentionally weak (it
  exists to drive games headlessly for the bench/tests, not to play well).

## How to run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r pool/requirements.txt          # numpy (+ pygame for the UI)

# Headless validation (no pygame needed):
python -m pool.tools.sanity_physics
python -m pool.tools.sanity_rules
python -m pool.tools.bench 20
pytest pool/tests

# Play (once pool/ui exists):
python -m pool.ui.app
```

## Conventions / guardrails

- Never import pygame from `pool/engine/`. Never put pixel units in the engine.
- Keep physics deterministic: no `Math.random`-style nondeterminism, no set
  ordering affecting results; thread the seeded `np.random.Generator`.
- Two-phase rules evaluation: detect fouls first, resolve 8-ball game-enders
  before continue/turn-pass logic (order matters — see `rules.evaluate`).
- Add a sanity/pytest check for any new physics or rules behavior; validate
  headlessly before touching the UI.
