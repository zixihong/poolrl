"""FastAPI backend exposing the headless engine to the web UI.

The browser renders and handles input, but every shot is computed by the real
Python engine here and returned as animation frames + new state — so the game you
play and the dynamics the RL env trains on are identical (one physics source).
"""
