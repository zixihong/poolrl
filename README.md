# Pool RL — GamePigeon-style 8-ball

A GamePigeon-style **8-ball pool game**, built as the foundation for a
**reinforcement-learning environment** that trains an agent to play pool.

- **Engine** (`pool/engine/`): numpy-only, deterministic, headless 2D pool physics
  + full 8-ball rules. No UI deps — the future RL env imports only this.
- **API** (`pool/server/`): a FastAPI app that runs shots on the engine and returns
  animation frames + state as JSON.
- **Web UI** (`web/`): a Next.js + canvas front-end. Renders and handles input;
  all physics is computed by the Python engine over the API.
- **RL** (`pool/env.py`): a Gymnasium environment over the engine. *(planned)*

One physics source (the engine) powers both the game and RL — what you play is what
the agent trains on. See [CLAUDE.md](CLAUDE.md) for architecture, [PLAN.md](PLAN.md)
for the phased plan.

## Run the game

Two processes:

```bash
# Backend (terminal A)
python -m venv .venv && source .venv/bin/activate
pip install -r pool/requirements.txt          # numpy + fastapi + uvicorn
uvicorn pool.server.app:app --reload --port 8000

# Front-end (terminal B)
cd web && npm install && npm run dev           # open http://localhost:3000
```

Controls: move the mouse to aim · hold + drag the left button to set power, release
to shoot · arrow keys add spin · on a foul, click a legal spot to place the cue ball.

## Headless validation (no servers needed)

```bash
python -m pool.tools.sanity_physics    # physics invariants
python -m pool.tools.sanity_rules      # 8-ball rules
python -m pool.tools.bench 20          # self-play throughput
pytest pool/tests                      # full test suite
```

## Status

Engine + rules + FastAPI backend + playable Next.js web UI complete and tested.
The Gymnasium RL environment is the next milestone.
