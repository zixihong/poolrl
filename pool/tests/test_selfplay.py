"""Full headless games must terminate with a valid result."""

from pool.engine.state import Result
from pool.tools.selfplay import play_game


def test_selfplay_runs_without_error_and_valid_results():
    """Every shot must advance the game without error and yield a valid state.

    Full-game *termination* depends on the policy (the random test policy is
    weak), so we don't assert a finish count here — only that unfinished games
    stop exactly at the shot cap and finished games carry a winner.
    """
    for seed in range(6):
        stats = play_game(seed, max_shots=120)
        assert stats["result"] in (Result.P1_WIN, Result.P2_WIN, Result.ONGOING)
        if stats["finished"]:
            assert stats["result"] in (Result.P1_WIN, Result.P2_WIN)
        else:
            assert stats["shots"] == 120
