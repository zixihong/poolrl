"""In-memory game store keyed by id (Redis later, same interface).

Mirrors the engine's "load session -> run -> save" model. One PoolGame per id.
"""

from __future__ import annotations

import itertools
import threading

from pool.engine.game import PoolGame

_counter = itertools.count(1)
_lock = threading.Lock()
_games: dict[str, PoolGame] = {}


def create(seed: int) -> tuple[str, PoolGame]:
    with _lock:
        gid = f"g{next(_counter)}"
        game = PoolGame(seed=seed)
        _games[gid] = game
        return gid, game


def get(gid: str) -> PoolGame | None:
    return _games.get(gid)


def drop(gid: str) -> bool:
    with _lock:
        return _games.pop(gid, None) is not None
