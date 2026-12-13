# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Tone curves: a monotone cubic through the control points (Fritsch-Carlson).

Monotone means the curve can't overshoot between points, so it never inverts tones the
way an ordinary spline can when you pull points close together.
"""

from __future__ import annotations

import numpy as np


def clean_points(points) -> np.ndarray:
    """Sort, clamp to [0,1], drop duplicate x values, and make sure the ends exist."""
    pts = sorted((min(max(float(x), 0.0), 1.0), min(max(float(y), 0.0), 1.0)) for x, y in points)
    out: list[tuple[float, float]] = []
    for x, y in pts:
        if out and x - out[-1][0] < 1e-4:
            continue
        out.append((x, y))
    if not out or out[0][0] > 0.0:
        out.insert(0, (0.0, out[0][1] if out else 0.0))
    if out[-1][0] < 1.0:
        out.append((1.0, out[-1][1]))
    return np.asarray(out, dtype=np.float64)


def is_identity(points) -> bool:
    p = clean_points(points)
    return len(p) == 2 and np.allclose(p, [[0, 0], [1, 1]])


def monotone_cubic(points, n: int = 4096) -> np.ndarray:
    """Sample the curve at n evenly spaced inputs in [0,1]. Returns float32 (n,)."""
    p = clean_points(points)
    x, y = p[:, 0], p[:, 1]
    xs = np.linspace(0.0, 1.0, n)
    if len(x) == 2:
        return np.interp(xs, x, y).astype(np.float32)
    h = np.diff(x)
    delta = np.diff(y) / h
    m = np.empty(len(x))
    m[0], m[-1] = delta[0], delta[-1]
    m[1:-1] = (delta[:-1] + delta[1:]) / 2
    flat = delta == 0
    for k in range(len(delta)):
        if flat[k]:
            m[k] = m[k + 1] = 0.0
        else:
            a, b = m[k] / delta[k], m[k + 1] / delta[k]
            s = a * a + b * b
            if s > 9:
                t = 3 / np.sqrt(s)
                m[k], m[k + 1] = t * a * delta[k], t * b * delta[k]
    idx = np.clip(np.searchsorted(x, xs, side="right") - 1, 0, len(h) - 1)
    t = (xs - x[idx]) / h[idx]
    t2, t3 = t * t, t * t * t
    ys = (
        (2 * t3 - 3 * t2 + 1) * y[idx]
        + (t3 - 2 * t2 + t) * h[idx] * m[idx]
        + (-2 * t3 + 3 * t2) * y[idx + 1]
        + (t3 - t2) * h[idx] * m[idx + 1]
    )
    return np.clip(ys, 0.0, 1.0).astype(np.float32)
