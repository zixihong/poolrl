"""FastAPI app: serve table config, create games, and run shots via the engine.

Run: ``uvicorn pool.server.app:app --reload --port 8000``

Endpoints
  GET  /api/config               static table geometry (for rendering + aim line)
  POST /api/games                create a game -> {id, state}
  GET  /api/games/{id}           current state
  POST /api/games/{id}/shot      run a shot -> {shot (frames...), state}
  POST /api/games/{id}/reset     re-rack -> {state}
  POST /api/games/{id}/placement check a ball-in-hand cue placement -> {legal}
"""

from __future__ import annotations

import random
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from pool.engine.state import ShotAction
from pool.server import serialize, store

app = FastAPI(title="Pool engine API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class NewGame(BaseModel):
    seed: Optional[int] = None


class ShotBody(BaseModel):
    angle: float
    power: float = Field(ge=0.0, le=1.0)
    spin: tuple[float, float] = (0.0, 0.0)
    cue_ball_pos: Optional[tuple[float, float]] = None


class Placement(BaseModel):
    x: float
    y: float


def _require(gid: str):
    game = store.get(gid)
    if game is None:
        raise HTTPException(status_code=404, detail="game not found")
    return game


@app.get("/api/config")
def get_config():
    return serialize.config_dict()


@app.post("/api/games")
def new_game(body: NewGame):
    seed = body.seed if body.seed is not None else random.randrange(1_000_000)
    gid, game = store.create(seed)
    return {"id": gid, "seed": seed, "state": serialize.state_dict(game.state)}


@app.get("/api/games/{gid}")
def get_game(gid: str):
    game = _require(gid)
    return {"state": serialize.state_dict(game.state)}


@app.post("/api/games/{gid}/reset")
def reset_game(gid: str, body: NewGame):
    game = _require(gid)
    if body.seed is not None:
        game.reset(body.seed)
    else:
        game.reset(random.randrange(1_000_000))
    return {"state": serialize.state_dict(game.state)}


@app.post("/api/games/{gid}/placement")
def check_placement(gid: str, body: Placement):
    game = _require(gid)
    return {"legal": bool(game.placement_legal((body.x, body.y)))}


@app.post("/api/games/{gid}/shot")
def take_shot(gid: str, body: ShotBody):
    game = _require(gid)
    action = ShotAction(
        angle=body.angle,
        power=body.power,
        spin=tuple(body.spin),
        cue_ball_pos=tuple(body.cue_ball_pos) if body.cue_ball_pos is not None else None,
    )
    try:
        result, state = game.apply_shot(action, record_frames=True)
    except (ValueError, RuntimeError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"shot": serialize.shot_dict(result), "state": serialize.state_dict(state)}
