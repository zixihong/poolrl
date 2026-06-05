# Pool RL — GamePigeon-style 8-ball

A GamePigeon-style **8-ball pool game in Python**, built as the foundation for a
**reinforcement-learning environment** that trains an agent to play pool.

- **Engine** (`pool/engine/`): numpy-only, deterministic, headless 2D pool physics
  + full 8-ball rules. No pygame — the future RL env imports only this.
- **UI** (`pool/ui/`): a pygame window to play with a mouse. **Playable** —
  `python -m pool.ui.app`.
- **RL** (`pool/env.py`): a Gymnasium environment over the engine. *(planned)*

See [CLAUDE.md](CLAUDE.md) for architecture and decisions, [PLAN.md](PLAN.md) for the
phased build plan.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r pool/requirements.txt   # numpy + pygame
```

## Run

```bash
# Headless validation (numpy only — no display required):
python -m pool.tools.sanity_physics    # physics invariants
python -m pool.tools.sanity_rules      # 8-ball rules
python -m pool.tools.bench 20          # self-play throughput
pytest pool/tests                      # full test suite

# Play with a mouse (once the UI lands):
python -m pool.ui.app
```

## Status

Engine + rules + playable pygame UI complete and tested. The Gymnasium RL
environment is the next milestone.
