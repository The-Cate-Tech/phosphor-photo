# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The edit pipeline: (linear image, EditState) -> display-referred picture.

Order matters, and it is fixed so the same sliders always mean the same thing:

  geometry (S35 crop, desqueeze, rotate, flip, straighten, crop) -> input space (V-Log -> linear Rec.709) -> exposure, white balance (scene-linear light)
           -> encode to sRGB (everything below works on display values)
           -> noise reduction -> blacks/whites -> highlights/shadows -> contrast
           -> tone curve -> HSL -> vibrance/saturation -> lift/gamma/gain wheels
           -> LUT -> sharpen -> clarity -> vignette -> clip

Input is float32 (H,W,3), linear light, sRGB/Rec.709 primaries, 1.0 = diffuse white.
Output is float32 (H,W,3) in [0,1], sRGB-encoded.

`scale` is (this image's long edge) / (full-size long edge). Pixel-radius tools
(sharpen, noise reduction) multiply their radii by it, so a preview approximates what
export will do.
"""

from __future__ import annotations

import colorsys
import time

import cv2
import numpy as np

from . import colorspaces, curves
from .edits import EditState, HSL_CENTERS
from .lut import apply_lut, get_lut

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


# ------------------------------------------------------------------ transfer functions
def srgb_encode(x: np.ndarray) -> np.ndarray:
    """Linear -> sRGB. Values above 1 are kept (not clipped) so highlights stay recoverable."""
    x = np.maximum(x, 0.0)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(np.maximum(x, 0.0031308), 1 / 2.4) - 0.055).astype(
        np.float32
    )


def srgb_decode(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, None)
    return np.where(x <= 0.04045, x / 12.92, np.power((x + 0.055) / 1.055, 2.4)).astype(np.float32)


_U8_TO_LINEAR = srgb_decode(np.arange(256, dtype=np.float32) / 255.0)


def uint8_srgb_to_linear(img: np.ndarray) -> np.ndarray:
    """8-bit sRGB (H,W,3) -> linear float32, through a 256-entry table."""
    return _U8_TO_LINEAR[img]


def luma(img: np.ndarray) -> np.ndarray:
    return img @ LUMA


def _smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ------------------------------------------------------------------ individual steps
# ---- anamorphic
S35_CROP = 1.5  # full frame -> Super 35 / APS-C, the same 1.5x the Lumix S5 bodies use
SQUEEZE_PRESETS = (1.25, 1.33, 1.5, 1.55, 1.6, 1.65, 1.8, 2.0)


def _s35_box(w: int, h: int) -> tuple[int, int, int, int]:
    cw, ch = max(int(round(w / S35_CROP)), 1), max(int(round(h / S35_CROP)), 1)
    x, y = (w - cw) // 2, (h - ch) // 2
    return x, y, cw, ch


def squeezed_vertically(w: int, h: int, st: EditState) -> bool:
    """True if the lens squeezed the picture's height rather than its width.

    The squeeze runs along the sensor's long side. Decoders turn a photo shot with the camera
    on its side upright before we see it, so there the squeezed side is the picture's height."""
    if st.ana_axis == "auto":
        return h > w
    return st.ana_axis == "vertical"


def _desqueezed(w: int, h: int, st: EditState, vertical: bool) -> tuple[int, int]:
    if st.squeeze <= 1.0:
        return w, h
    stretch = st.ana_fit != "height"
    if vertical == stretch:  # the height changes: stretched if squeezed, shrunk if not
        return w, max(int(round(h * st.squeeze if stretch else h / st.squeeze)), 1)
    return max(int(round(w * st.squeeze if stretch else w / st.squeeze)), 1), h


def anamorphic_size(w: int, h: int, st: EditState) -> tuple[int, int]:
    """Width and height after the S35 crop and the desqueeze (before rotation)."""
    vertical = squeezed_vertically(w, h, st)
    if st.ana_format == "s35_crop":
        _, _, w, h = _s35_box(w, h)
    return _desqueezed(w, h, st, vertical)


def straightened_size(w: int, h: int, angle: float) -> tuple[int, int]:
    """Turning a picture leaves empty corners. This is the size of the biggest upright frame of
    the same shape that has none."""
    if not angle:
        return w, h
    c, s = np.cos(np.radians(abs(angle))), np.sin(np.radians(abs(angle)))
    k = min(w / (w * c + h * s), h / (w * s + h * c))
    return max(int(w * k), 1), max(int(h * k), 1)


def crop_box(w: int, h: int, crop: list) -> tuple[int, int, int, int]:
    """The crop in whole pixels of a w x h picture: x, y, width, height."""
    x0 = min(int(round(crop[0] * w)), w - 1)
    y0 = min(int(round(crop[1] * h)), h - 1)
    x1 = min(max(int(round((crop[0] + crop[2]) * w)), x0 + 1), w)
    y1 = min(max(int(round((crop[1] + crop[3]) * h)), y0 + 1), h)
    return x0, y0, x1 - x0, y1 - y0


def uncropped_size(w: int, h: int, st: EditState) -> tuple[int, int]:
    """Width and height of everything but the crop, for a source of w x h."""
    w, h = anamorphic_size(w, h, st)
    if st.rotate % 2:
        w, h = h, w
    return straightened_size(w, h, st.angle)


def geometry_size(w: int, h: int, st: EditState) -> tuple[int, int]:
    """Width and height of the finished picture for a source of w x h."""
    return crop_box(*uncropped_size(w, h, st), st.crop)[2:]


def apply_anamorphic(img: np.ndarray, st: EditState) -> np.ndarray:
    """S35 crop, then undo the lens's squeeze. Runs before the user's own rotation."""
    h, w = img.shape[:2]
    vertical = squeezed_vertically(w, h, st)
    if st.ana_format == "s35_crop":
        x, y, cw, ch = _s35_box(w, h)
        img = img[y : y + ch, x : x + cw]
        h, w = ch, cw
    size = _desqueezed(w, h, st, vertical)
    if size != (w, h):
        if st.ana_fit == "height":  # shrinking: area averaging, no ringing
            img = cv2.resize(np.ascontiguousarray(img), size, interpolation=cv2.INTER_AREA)
        else:  # enlarging: bicubic; clamp the tiny negative undershoot it can make
            img = np.maximum(cv2.resize(np.ascontiguousarray(img), size, interpolation=cv2.INTER_CUBIC), 0.0)
    return img


def apply_geometry(img: np.ndarray, st: EditState) -> np.ndarray:
    img = apply_anamorphic(img, st)
    if st.rotate % 4:
        img = np.rot90(img, k=-(st.rotate % 4))
    if st.flip_h:
        img = img[:, ::-1]
    if st.flip_v:
        img = img[::-1, :]
    h, w = img.shape[:2]
    sw, sh = straightened_size(w, h, st.angle)
    x, y, cw, ch = crop_box(sw, sh, st.crop)
    if not st.angle:
        return np.ascontiguousarray(img[y : y + ch, x : x + cw])
    # turn and crop in one step, so the picture is resampled once and only where it's kept.
    # Maps each output pixel centre back to where it came from.
    c, s = np.cos(np.radians(st.angle)), np.sin(np.radians(st.angle))
    dx, dy = x + 0.5 - sw / 2, y + 0.5 - sh / 2
    m = np.array([[c, s, c * dx + s * dy + w / 2 - 0.5], [-s, c, -s * dx + c * dy + h / 2 - 0.5]])
    out = cv2.warpAffine(np.ascontiguousarray(img), m, (cw, ch), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                         borderMode=cv2.BORDER_REPLICATE)  # fmt: skip
    return np.maximum(out, 0.0)


def wb_gains(temp: float, tint: float) -> np.ndarray:
    """Relative white balance as RGB gains with luminance held constant.
    +temp warms (more red, less blue); +tint pushes towards magenta (less green)."""
    t = temp / 100.0 * 0.45
    g = tint / 100.0 * 0.35
    gains = np.array([np.exp(t), np.exp(-g), np.exp(-t)], dtype=np.float32)
    return gains / float(gains @ LUMA)


def s_curve(x: np.ndarray, k: float) -> np.ndarray:
    """Symmetric contrast curve about 0.5. k>1 steepens, k<1 flattens; 0, 0.5 and 1 are fixed."""
    xc = np.clip(x, 0.0, 1.0)
    lo = 0.5 * np.power(2.0 * xc, k)
    hi = 1.0 - 0.5 * np.power(2.0 * (1.0 - xc), k)
    return np.where(x > 1.0, x, np.where(xc < 0.5, lo, hi))


def wheel_tint(x: float, y: float) -> np.ndarray:
    """A colour-wheel position as a neutral-average RGB offset in about [-0.67, 0.67]."""
    r = min(1.0, float(np.hypot(x, y)))
    if r < 1e-6:
        return np.zeros(3, np.float32)
    hue = (np.degrees(np.arctan2(y, x)) % 360.0) / 360.0
    rgb = np.array(colorsys.hsv_to_rgb(hue, 1.0, 1.0), dtype=np.float32)
    return (rgb - rgb.mean()) * r


def _wheel_active(w) -> bool:
    return any(abs(v) > 1e-6 for v in w)


def apply_noise_reduction(d: np.ndarray, st: EditState, scale: float) -> np.ndarray:
    if st.nr_chroma > 0:
        ycc = cv2.cvtColor(d, cv2.COLOR_RGB2YCrCb)
        sigma = max(0.5, st.nr_chroma / 100.0 * 8.0 * max(scale, 0.25))
        for c in (1, 2):
            ycc[..., c] = cv2.GaussianBlur(np.ascontiguousarray(ycc[..., c]), (0, 0), sigma)
        d = cv2.cvtColor(ycc, cv2.COLOR_YCrCb2RGB)
    if st.nr_luma > 0:
        ycc = cv2.cvtColor(d, cv2.COLOR_RGB2YCrCb)
        y = np.ascontiguousarray(ycc[..., 0])
        amt = st.nr_luma / 100.0
        for _ in range(1 + int(amt * 2)):
            y = cv2.bilateralFilter(y, 7, 0.02 + 0.12 * amt, 3.0)
        ycc[..., 0] = y
        d = cv2.cvtColor(ycc, cv2.COLOR_YCrCb2RGB)
    return np.maximum(d, 0.0)


def apply_hsl(d: np.ndarray, st: EditState) -> np.ndarray:
    active = [i for i in range(len(HSL_CENTERS)) if st.hsl_hue[i] or st.hsl_sat[i] or st.hsl_lum[i]]
    if not active:
        return d
    hsv = cv2.cvtColor(np.clip(d, 0.0, 1.0), cv2.COLOR_RGB2HSV)  # H in degrees [0,360)
    h = hsv[..., 0]
    dh = np.zeros_like(h)
    ds = np.zeros_like(h)
    dv = np.zeros_like(h)
    for i in active:
        dist = np.abs((h - HSL_CENTERS[i] + 180.0) % 360.0 - 180.0)
        w = np.clip(1.0 - dist / 60.0, 0.0, 1.0)
        # neutrals have no hue to speak of: fade the effect out as saturation goes to 0
        w = w * np.clip(hsv[..., 1] * 4.0, 0.0, 1.0)
        dh += w * (st.hsl_hue[i] / 100.0 * 30.0)
        ds += w * (st.hsl_sat[i] / 100.0)
        dv += w * (st.hsl_lum[i] / 100.0)
    hsv[..., 0] = (h + dh) % 360.0
    hsv[..., 1] = np.clip(hsv[..., 1] * (1.0 + ds), 0.0, 1.0)
    hsv[..., 2] = np.clip(hsv[..., 2] * np.power(2.0, dv * 0.7), 0.0, 1.0)
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)


def apply_wheels(d: np.ndarray, st: EditState) -> np.ndarray:
    if not (_wheel_active(st.lift) or _wheel_active(st.gamma) or _wheel_active(st.gain)):
        return d
    tl = wheel_tint(st.lift[0], st.lift[1])
    tm = wheel_tint(st.gamma[0], st.gamma[1])
    tg = wheel_tint(st.gain[0], st.gain[1])
    lift = st.lift[2] / 100.0 * 0.15 + tl * 0.25
    gain = np.maximum(1.0 + st.gain[2] / 100.0 * 0.6 + tg * 0.6, 0.05)
    gamma = np.power(2.0, st.gamma[2] / 100.0 * 0.8 + tm * 0.8)
    x = np.maximum(d, 0.0)
    x = x + lift.astype(np.float32) * np.maximum(1.0 - x, 0.0)
    x = x * gain.astype(np.float32)
    return np.power(np.maximum(x, 0.0), (1.0 / gamma).astype(np.float32)).astype(np.float32)


def apply_curve(d: np.ndarray, points) -> np.ndarray:
    if curves.is_identity(points):
        return d
    n = 16384  # fine enough that a 16-bit export shows no steps (a curve's slope is rarely > 4)
    table = curves.monotone_cubic(points, n)
    idx = np.clip(d * np.float32(n - 1) + 0.5, 0.0, n - 1).astype(np.int32)
    out = table.take(idx)
    return out + np.maximum(d - 1.0, 0.0)  # keep headroom above 1 attached to the curve's end


def _vignette_mask(h: int, w: int, midpoint: float, feather: float) -> np.ndarray:
    yy = (np.arange(h, dtype=np.float32) - (h - 1) / 2) / max((h - 1) / 2, 1)
    xx = (np.arange(w, dtype=np.float32) - (w - 1) / 2) / max((w - 1) / 2, 1)
    r = np.sqrt(xx[None, :] ** 2 + yy[:, None] ** 2) / np.sqrt(2.0)  # 0 centre .. 1 corner
    start = midpoint / 100.0 * 0.9
    width = 0.1 + feather / 100.0 * 0.9
    return _smoothstep(start, start + width, r).astype(np.float32)


# ------------------------------------------------------------------ the whole thing
def render(linear: np.ndarray, st: EditState, scale: float = 1.0, timings: dict | None = None) -> np.ndarray:
    def mark(name: str, t0: float) -> None:
        if timings is not None:
            timings[name] = time.perf_counter() - t0

    t = time.perf_counter()
    img = apply_geometry(linear.astype(np.float32, copy=False), st)
    mark("geometry", t)

    # ---- input space: a V-Log file's values are log code values, not sRGB
    if st.input_space == "vlog":
        img = colorspaces.vlog_image_to_linear709(srgb_encode(img))

    # ---- scene-linear
    t = time.perf_counter()
    if st.exposure:
        img = img * np.float32(2.0**st.exposure)
    if st.temp or st.tint:
        img = img * wb_gains(st.temp, st.tint)
    d = srgb_encode(img)
    mark("linear+encode", t)

    # ---- display-referred
    t = time.perf_counter()
    if st.nr_luma > 0 or st.nr_chroma > 0:
        d = apply_noise_reduction(d, st, scale)
    mark("noise", t)

    t = time.perf_counter()
    if st.blacks or st.whites:
        bp = -st.blacks / 100.0 * 0.08
        wp = 1.0 - st.whites / 100.0 * 0.15
        d = (d - bp) / (wp - bp)
        d = np.maximum(d, 0.0)
    if st.highlights or st.shadows:
        lum = luma(d)
        mh = _smoothstep(0.4, 1.0, lum)
        ms = 1.0 - _smoothstep(0.0, 0.6, lum)
        ev = (st.highlights / 100.0) * 1.5 * mh + (st.shadows / 100.0) * 1.5 * ms
        d = d * np.power(2.0, ev)[..., None].astype(np.float32)
    if st.contrast:
        lum = luma(d)
        k = 2.0 ** (st.contrast / 100.0)
        ratio = np.clip(s_curve(lum, k) / np.maximum(lum, 1e-4), 0.0, 4.0)
        d = d * ratio[..., None]
    mark("tone", t)

    t = time.perf_counter()
    d = apply_curve(d, st.curve)
    mark("curve", t)

    t = time.perf_counter()
    d = apply_hsl(d, st)
    mark("hsl", t)

    t = time.perf_counter()
    if st.saturation or st.vibrance:
        lum = luma(d)[..., None]
        chroma = d - lum
        fac = 1.0 + st.saturation / 100.0
        if st.vibrance:
            mx, mn = d.max(axis=-1), d.min(axis=-1)
            sat_now = np.clip((mx - mn) / np.maximum(mx, 1e-4), 0.0, 1.0)
            fac = fac * (1.0 + st.vibrance / 100.0 * (1.0 - sat_now))[..., None]
        d = lum + chroma * np.maximum(fac, 0.0)
        d = np.maximum(d, 0.0)
    d = apply_wheels(d, st)
    mark("colour", t)

    t = time.perf_counter()
    lut = get_lut(st.lut) if st.lut else None
    if lut is not None and st.lut_strength > 0:
        d = np.clip(d, 0.0, 1.0)
        graded = apply_lut(d, lut)
        mix = st.lut_strength / 100.0
        d = graded if mix >= 1.0 else d + (graded - d) * mix
    mark("lut", t)

    t = time.perf_counter()
    h, w, _ = d.shape
    if st.sharpen_amount > 0:
        sigma = max(0.5, st.sharpen_radius * scale)
        y = luma(d)
        blur = cv2.GaussianBlur(y, (0, 0), sigma)
        d = d + ((st.sharpen_amount / 100.0) * (y - blur))[..., None]
    if st.clarity:
        y = luma(np.clip(d, 0.0, 1.0))
        small_w, small_h = max(w // 4, 1), max(h // 4, 1)
        sigma = 0.012 * max(w, h) / 4.0
        small = cv2.GaussianBlur(cv2.resize(y, (small_w, small_h), interpolation=cv2.INTER_AREA), (0, 0), sigma)
        blur = cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)
        mid = 1.0 - np.square(2.0 * y - 1.0)
        d = d + (st.clarity / 100.0 * 0.9 * mid * (y - blur))[..., None]
    mark("detail", t)

    t = time.perf_counter()
    if st.vignette:
        mask = _vignette_mask(h, w, st.vignette_midpoint, st.vignette_feather)
        d = d * np.power(2.0, st.vignette / 100.0 * 1.5 * mask)[..., None].astype(np.float32)
    mark("vignette", t)

    return np.clip(d, 0.0, 1.0).astype(np.float32, copy=False)


# ------------------------------------------------------------------ output helpers
def to_uint8(d: np.ndarray) -> np.ndarray:
    return np.rint(np.clip(d, 0.0, 1.0) * 255.0).astype(np.uint8)


def to_uint16(d: np.ndarray) -> np.ndarray:
    return np.rint(np.clip(d, 0.0, 1.0) * 65535.0).astype(np.uint16)


def clipping_masks(d: np.ndarray, hi: float = 0.995, lo: float = 0.005) -> tuple[np.ndarray, np.ndarray]:
    """(blown highlights, crushed shadows) as boolean masks, for the J-key overlay."""
    return (d.max(axis=-1) >= hi), (d.max(axis=-1) <= lo)


def histogram(d: np.ndarray, bins: int = 256, max_side: int = 512) -> np.ndarray:
    """(4, bins) counts: R, G, B, luma. Computed on a downsized copy, so it's cheap."""
    h, w, _ = d.shape
    s = max(h, w) / max_side
    if s > 1:
        d = cv2.resize(d, (max(int(w / s), 1), max(int(h / s), 1)), interpolation=cv2.INTER_AREA)
    u8 = to_uint8(d)
    out = np.zeros((4, bins), np.float32)
    for c in range(3):
        out[c] = np.bincount(u8[..., c].ravel(), minlength=256)[:bins]
    y = to_uint8(luma(d.astype(np.float32)))
    out[3] = np.bincount(y.ravel(), minlength=256)[:bins]
    return out
