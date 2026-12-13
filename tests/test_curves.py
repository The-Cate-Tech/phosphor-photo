# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
import numpy as np

from phosphor_photo.core import curves


def test_identity():
    assert curves.is_identity([[0, 0], [1, 1]])
    c = curves.monotone_cubic([[0, 0], [1, 1]], 5)
    assert np.allclose(c, [0, 0.25, 0.5, 0.75, 1])


def test_passes_through_control_points_and_is_monotone():
    pts = [[0, 0], [0.25, 0.1], [0.5, 0.55], [0.75, 0.9], [1, 1]]
    c = curves.monotone_cubic(pts, 4001)
    for x, y in pts:
        assert abs(c[int(round(x * 4000))] - y) < 2e-3
    assert np.all(np.diff(c) >= -1e-6)


def test_no_overshoot_with_close_points():
    c = curves.monotone_cubic([[0, 0], [0.4, 0.1], [0.45, 0.9], [1, 1]], 2001)
    assert c.min() >= 0 and c.max() <= 1
    assert np.all(np.diff(c) >= -1e-6)


def test_clean_points_adds_ends_sorts_and_dedupes():
    p = curves.clean_points([[0.5, 0.5], [0.2, 0.1], [0.2001, 0.9], [1.5, 2.0]])
    assert p[0][0] == 0.0 and p[-1][0] == 1.0
    assert list(p[:, 0]) == sorted(p[:, 0])
    assert len(set(np.round(p[:, 0], 3))) == len(p)
    assert p.min() >= 0 and p.max() <= 1
