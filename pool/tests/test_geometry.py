"""Geometry helpers + table-shape sanity."""

import numpy as np

from pool.engine import constants as C
from pool.engine import geometry as G


def test_normalize_and_reflect():
    v = np.array([3.0, 4.0])
    assert abs(G.norm(v) - 5.0) < 1e-9
    assert abs(G.norm(G.normalize(v)) - 1.0) < 1e-9
    # Reflecting straight-down velocity about an upward normal flips y.
    r = G.reflect(np.array([0.0, -2.0]), np.array([0.0, 1.0]))
    assert np.allclose(r, [0.0, 2.0])


def test_closest_point_on_segment_clamps():
    a, b = np.array([0.0, 0.0]), np.array([10.0, 0.0])
    assert np.allclose(G.closest_point_on_segment(np.array([5.0, 5.0]), a, b), [5.0, 0.0])
    assert np.allclose(G.closest_point_on_segment(np.array([-3.0, 1.0]), a, b), [0.0, 0.0])
    assert np.allclose(G.closest_point_on_segment(np.array([99.0, 1.0]), a, b), [10.0, 0.0])


def test_kitchen_and_on_table():
    assert G.point_in_kitchen(np.array([10.0, 25.0]))
    assert not G.point_in_kitchen(np.array([90.0, 25.0]))
    assert G.point_on_table(np.array([50.0, 25.0]))
    assert not G.point_on_table(np.array([-1.0, 25.0]))


def test_six_pockets_and_cushions_exist():
    assert len(C.POCKETS) == 6
    assert len(G.CUSHIONS) == 6  # 2 bottom + 2 top + 1 left + 1 right
