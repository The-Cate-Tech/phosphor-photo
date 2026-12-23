# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Crop-frame arithmetic. No Qt here, so it can be tested on its own.

A frame is (x, y, w, h) in pixels of the straightened picture, W x H. In an EditState the
same frame is stored as fractions of W and H, so it means the same thing at any size.
"""

from __future__ import annotations

Frame = tuple[float, float, float, float]

# key, label, long side / short side (None = free, 0 = the picture's own shape)
RATIOS = (
    ("free", "Free", None),
    ("original", "As shot", 0.0),
    ("1:1", "1:1 square", 1.0),
    ("5:4", "5:4", 5 / 4),
    ("4:3", "4:3", 4 / 3),
    ("3:2", "3:2", 3 / 2),
    ("16:9", "16:9", 16 / 9),
    ("1.85", "1.85:1 cinema", 1.85),
    ("2.39", "2.39:1 anamorphic", 2.39),
    ("2.76", "2.76:1 ultra wide", 2.76),
)
RATIO_KEYS = tuple(r[0] for r in RATIOS)


def locked_aspect(key: str, W: float, H: float, portrait: bool | None = None) -> float | None:
    """Width / height the frame must keep, or None if it's free. `portrait` turns the ratio
    on its side; by default it lies the way the picture does."""
    value = next((v for k, _l, v in RATIOS if k == key), None)
    if value is None:
        return None
    if portrait is None:
        portrait = H > W
    if value == 0.0:
        value = max(W, H) / max(min(W, H), 1e-9)
    return 1.0 / value if portrait else value


def fit_aspect(aspect: float, W: float, H: float, centre: tuple[float, float] | None = None) -> Frame:
    """The biggest frame of that shape, as near to `centre` as the edges allow."""
    w = min(W, H * aspect)
    h = w / aspect
    cx, cy = centre or (W / 2, H / 2)
    return min(max(cx - w / 2, 0.0), W - w), min(max(cy - h / 2, 0.0), H - h), w, h


def move(f: Frame, dx: float, dy: float, W: float, H: float) -> Frame:
    x, y, w, h = f
    return min(max(x + dx, 0.0), W - w), min(max(y + dy, 0.0), H - h), w, h


def resize(f: Frame, handle: str, px: float, py: float, W: float, H: float, aspect: float | None, smallest: float) -> Frame:
    """Drag `handle` ("n", "se", ...) of the frame to (px, py). Stays inside the picture,
    never gets smaller than `smallest`, never turns inside out."""
    x0, y0, x1, y1 = f[0], f[1], f[0] + f[2], f[1] + f[3]
    smallest = min(smallest, W, H)
    if aspect is None:
        if "w" in handle:
            x0 = min(max(px, 0.0), x1 - smallest)
        if "e" in handle:
            x1 = max(min(px, W), x0 + smallest)
        if "n" in handle:
            y0 = min(max(py, 0.0), y1 - smallest)
        if "s" in handle:
            y1 = max(min(py, H), y0 + smallest)
        x0, y0, x1, y1 = max(x0, 0.0), max(y0, 0.0), min(x1, W), min(y1, H)
        return x0, y0, x1 - x0, y1 - y0

    # with a fixed shape: work out the width wanted, then the most the edges allow
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    wide = px - x0 if "e" in handle else x1 - px
    tall = py - y0 if "s" in handle else y1 - py
    if handle in ("e", "w"):
        want, room_h = wide, 2 * min(cy, H - cy)
        room_w = W - x0 if handle == "e" else x1
    elif handle in ("n", "s"):
        want, room_w = tall * aspect, 2 * min(cx, W - cx)
        room_h = H - y0 if handle == "s" else y1
    else:
        want = max(wide, tall * aspect)
        room_w = W - x0 if "e" in handle else x1
        room_h = H - y0 if "s" in handle else y1
    most = min(room_w, room_h * aspect)
    least = min(max(smallest, smallest * aspect), most)
    w = min(max(want, least), most)
    h = w / aspect
    if handle in ("n", "s"):
        x0 = cx - w / 2
    elif "w" in handle:
        x0 = x1 - w
    if handle in ("e", "w"):
        y0 = cy - h / 2
    elif "n" in handle:
        y0 = y1 - h
    return x0, y0, w, h


# ---- keeping a stored frame on the same part of the picture when it's turned or mirrored
def turned(c: list, clockwise: bool) -> list:
    x, y, w, h = c
    return [1 - (y + h), x, h, w] if clockwise else [y, 1 - (x + w), h, w]


def mirrored(c: list, horizontally: bool) -> list:
    x, y, w, h = c
    return [1 - (x + w), y, w, h] if horizontally else [x, 1 - (y + h), w, h]


def level_angle(dx: float, dy: float) -> float:
    """How far (degrees, clockwise) to turn the picture so a line drawn along (dx, dy) comes
    out level, or upright if it was nearer to upright."""
    import math

    a = math.degrees(math.atan2(dy, dx))
    return -(((a + 45.0) % 90.0) - 45.0)
