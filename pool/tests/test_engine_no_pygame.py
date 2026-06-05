"""The engine must never depend on pygame (the RL env imports only the engine).

We run the check in a *subprocess* with pygame import blocked, so it fully
isolates from the test interpreter (mutating sys.modules in-process would poison
other tests) and is an honest end-to-end import test.
"""

import subprocess
import sys
import textwrap
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

CHILD = textwrap.dedent(
    """
    import builtins, sys
    _real = builtins.__import__
    def _blocked(name, *a, **k):
        if name == "pygame" or name.startswith("pygame."):
            raise ImportError("pygame is blocked")
        return _real(name, *a, **k)
    builtins.__import__ = _blocked

    import pool.engine as engine
    g = engine.PoolGame(seed=1)
    r, s = g.apply_shot(engine.ShotAction(angle=0.0, power=1.0), record_frames=False)
    assert r.end_state is s.table
    assert "pygame" not in sys.modules, "engine imported pygame!"
    print("ENGINE_OK")
    """
)


def test_engine_imports_and_runs_without_pygame():
    proc = subprocess.run(
        [sys.executable, "-c", CHILD],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout!r} stderr={proc.stderr!r}"
    assert "ENGINE_OK" in proc.stdout
