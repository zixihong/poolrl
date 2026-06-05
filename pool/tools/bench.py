"""Headless self-play benchmark (no pygame).

Run: ``python -m pool.tools.bench [n_games]``

Plays full games with a random-legal-shot policy, then reports shots/sec and the
fraction of games that reached a terminal result. This is the RL-readiness gate:
the engine must run many shots per second and games must terminate.
"""

from __future__ import annotations

import sys
import time

from pool.engine.state import Result
from pool.tools.selfplay import play_game


def main(argv: list[str]) -> int:
    n = int(argv[1]) if len(argv) > 1 else 20
    print(f"self-play benchmark: {n} games")
    t0 = time.perf_counter()
    total_shots = 0
    finished = 0
    wins = {Result.P1_WIN: 0, Result.P2_WIN: 0}
    for seed in range(n):
        stats = play_game(seed)
        total_shots += stats["shots"]
        finished += int(stats["finished"])
        if stats["result"] in wins:
            wins[stats["result"]] += 1
    dt = time.perf_counter() - t0

    print(f"  games finished: {finished}/{n}")
    print(f"  total shots:    {total_shots}  (avg {total_shots / n:.1f}/game)")
    print(f"  wall time:      {dt:.2f}s")
    print(f"  throughput:     {total_shots / dt:.0f} shots/sec, {n / dt:.1f} games/sec")
    print(f"  results:        P1 {wins[Result.P1_WIN]} / P2 {wins[Result.P2_WIN]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
