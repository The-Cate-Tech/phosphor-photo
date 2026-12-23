# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Draws the made-up photos in the store pictures, so they contain nobody else's work.
    python3 scripts/make-demo-photos.py FOLDER"""

import sys
from pathlib import Path

import cv2
import numpy as np

W, H = 3000, 2000


def ridge(rng, base, height, rough):
    y, x = np.zeros(W), np.arange(W) / W
    for o in range(1, 10):
        y += np.interp(x * 2**o, np.arange(2**o + 2), rng.uniform(-1, 1, 2**o + 2)) * rough**o
    return base - height * y


def scene(seed, top, low, sun, sun_at, land, trees=True, tilt=0.0):
    rng = np.random.default_rng(seed)
    horizon = int(H * 0.60)
    v = np.linspace(0, 1, horizon, dtype=np.float32)[:, None, None] ** 1.4
    img = np.zeros((H, W, 3), np.float32)
    img[:horizon] = np.array(top, np.float32) * (1 - v) + np.array(low, np.float32) * v
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    sx, sy = sun_at[0] * W, sun_at[1] * H
    d = np.sqrt((xx - sx) ** 2 + (yy - sy) ** 2) / H
    glow = (0.55 * np.exp(-d * 3.2) + 0.5 * np.exp(-d * 11) + 1.2 * (d < 0.021))[..., None]
    clouds = np.zeros((H, W), np.float32)
    for o in range(3, 9):
        clouds += cv2.resize(rng.uniform(0, 1, (2**o * 2 + 1, 2 ** (o - 1) + 1)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC) * 0.58 ** (o - 2)
    clouds = np.clip((clouds - np.percentile(clouds, 58)) * 1.7, 0, 1)[..., None] * np.clip(1.25 - yy / horizon, 0, 1)[..., None]
    img = img * (1 - 0.75 * clouds) + (np.array(sun, np.float32) * 0.85) * 0.75 * clouds
    img += glow * np.array(sun, np.float32)
    n = 5
    for i in range(n):
        k = i / (n - 1)
        line = ridge(rng, horizon - H * (0.10 - 0.095 * k), H * (0.13 - 0.085 * k), 0.56)
        if trees and i == n - 1:  # a line of firs
            for t in rng.integers(0, W, 420):
                h, w = rng.uniform(25, 95), rng.uniform(7, 17)
                a, b = max(int(t - w), 0), min(int(t + w), W)
                xs = np.arange(a, b)
                line[a:b] = np.minimum(line[a:b], line[min(t, W - 1)] - h * (1 - np.abs(xs - t) / w))
        haze = np.array(low, np.float32) * 0.75 + np.array(sun, np.float32) * 0.12
        colour = np.array(land, np.float32) * k + haze * (1 - k)
        m = np.clip(yy - line[None, :], 0, 1)[..., None]
        img = img * (1 - m) + colour * (0.82 + 0.18 * np.clip((yy - line[None, :]) / 160, 0, 1))[..., None] * m
    # the lake: the picture above, upside down, rippled and darker
    depth = H - horizon
    r = yy[horizon:] - horizon
    wave = sum(np.sin(r * f + xx[horizon:] * g + p) for f, g, p in ((0.55, 0.004, 0), (0.23, -0.006, 2), (0.9, 0.011, 4)))
    look = cv2.remap(img[:horizon], xx[horizon:] + wave * (1 + r / 30), horizon - 1 - r * 0.93 + wave * (0.6 + r / 90), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    img[horizon:] = cv2.GaussianBlur(look, (0, 0), 3) * (0.80 - 0.38 * (r / depth))[..., None]
    if tilt:
        img = cv2.warpAffine(img, cv2.getRotationMatrix2D((W / 2, H / 2), tilt, 1.09), (W, H), borderMode=cv2.BORDER_REFLECT)
    grain = cv2.GaussianBlur(rng.normal(0, 1, (H, W, 1)).astype(np.float32), (0, 0), 0.8)[..., None] * 0.012
    return np.clip(img + grain, 0, 1)


def main(folder):
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    shots = {
        "lake-dawn": (4, (.16, .23, .40), (.88, .62, .50), (1, .74, .48), (.66, .47), (.035, .05, .06)),
        "lake-morning": (11, (.30, .47, .68), (.82, .84, .82), (1, .95, .84), (.30, .30), (.06, .11, .08)),
        "blue-hour": (21, (.05, .08, .20), (.30, .36, .55), (.62, .66, .95), (.52, .33), (.015, .025, .05)),
        "last-light": (33, (.25, .15, .30), (.93, .47, .28), (1, .55, .28), (.40, .52), (.05, .03, .05)),
        "after-rain": (47, (.38, .44, .50), (.66, .71, .72), (.95, .95, .90), (.75, .22), (.05, .08, .07)),
    }
    for name, a in shots.items():
        img = scene(*a, tilt=-2.6 if name == "lake-morning" else 0.0)
        cv2.imwrite(str(out / f"{name}.jpg"), (img[..., ::-1] * 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 93])


if __name__ == "__main__":
    main(sys.argv[1])
