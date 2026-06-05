"""API smoke tests (skip cleanly if FastAPI/httpx aren't installed)."""

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from pool.engine import constants as C  # noqa: E402
from pool.server.app import app  # noqa: E402

client = TestClient(app)


def test_config_shape():
    cfg = client.get("/api/config").json()
    assert cfg["table"] == {"length": C.TABLE_LENGTH, "width": C.TABLE_WIDTH}
    assert len(cfg["pockets"]) == 6
    assert len(cfg["cushions"]) == 6


def test_new_game_and_break():
    g = client.post("/api/games", json={"seed": 2}).json()
    gid = g["id"]
    assert g["state"]["phase"] == "break"
    assert len(g["state"]["balls"]) == 16

    body = {"angle": 0.0, "power": 1.0, "spin": [0, 0],
            "cue_ball_pos": [C.HEAD_STRING_X, C.TABLE_WIDTH / 2]}
    r = client.post(f"/api/games/{gid}/shot", json=body).json()
    assert len(r["shot"]["frames"]) > 1
    assert r["shot"]["ball_order"][0] == C.CUE_NUMBER
    assert r["state"]["phase"] == "open"  # always open after a legal break


def test_missing_game_404():
    assert client.get("/api/games/nope").status_code == 404


def test_illegal_placement_in_kitchen_only():
    g = client.post("/api/games", json={"seed": 1}).json()
    gid = g["id"]
    # Break requires kitchen placement; center table is illegal.
    res = client.post(f"/api/games/{gid}/placement", json={"x": 50, "y": 25}).json()
    assert res["legal"] is False
