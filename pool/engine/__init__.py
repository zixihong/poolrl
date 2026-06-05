"""Headless pool engine: numpy-only physics, rules, and game state.

Nothing in this package may import pygame or anything from ``pool.ui``. The RL
environment (future) imports only from here. See ``tests/test_engine_no_pygame.py``.
"""

from pool.engine.config import GameConfig, PhysicsConfig
from pool.engine.game import PoolGame
from pool.engine.state import (
    Ball,
    BallState,
    Event,
    EventType,
    GameState,
    Group,
    Phase,
    Player,
    Result,
    ShotAction,
    ShotResult,
    TableState,
)

__all__ = [
    "GameConfig",
    "PhysicsConfig",
    "PoolGame",
    "Ball",
    "BallState",
    "Event",
    "EventType",
    "GameState",
    "Group",
    "Phase",
    "Player",
    "Result",
    "ShotAction",
    "ShotResult",
    "TableState",
]
