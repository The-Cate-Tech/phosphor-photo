# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Getting pictures in: RAW (through LibRaw), JPEG, PNG and TIFF.

Everything comes out as linear-light float32 RGB with sRGB/Rec.709 primaries, so the
pipeline never has to ask what it was handed.

RAW support is LibRaw's. RW2 (Panasonic Lumix) and DNG are the two formats this
project is tested against. LibRaw reads many more (see RAW_EXTENSIONS); those are
switched on, not tested.
"""

from __future__ import annotations

import io
import os
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from .pipeline import srgb_decode, uint8_srgb_to_linear

# Tested against the maintainer's own files.
TESTED_RAW = {".rw2", ".dng"}
# Everything else LibRaw can usually open. Enabled, not tested.
RAW_EXTENSIONS = TESTED_RAW | {
    ".cr2", ".cr3", ".crw", ".nef", ".nrw", ".arw", ".srf", ".sr2", ".raf", ".orf",
    ".pef", ".srw", ".rwl", ".3fr", ".iiq", ".erf", ".kdc", ".mrw", ".x3f", ".raw",
}  # fmt: skip
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
ALL_EXTENSIONS = RAW_EXTENSIONS | IMAGE_EXTENSIONS


class LoadError(Exception):
    """A file couldn't be opened. The message is fit to show the user."""


def is_raw(path: str | os.PathLike) -> bool:
    return Path(path).suffix.lower() in RAW_EXTENSIONS


def is_supported(path: str | os.PathLike) -> bool:
    return Path(path).suffix.lower() in ALL_EXTENSIONS


@dataclass
class LoadedImage:
    path: str
    linear: np.ndarray  # float32 (H,W,3), linear light
    raw: bool
    half_size: bool  # True if this is the fast half-resolution decode of a RAW
    baseline_ev: float = 0.0  # automatic exposure already applied to a RAW (not one of the user's edits)
    meta: dict = field(default_factory=dict)

    @property
    def long_edge(self) -> int:
        return max(self.linear.shape[:2])


def _decode_raw(path: str, half: bool) -> np.ndarray:
    import rawpy

    try:
        with rawpy.imread(path) as raw:
            rgb = raw.postprocess(
                use_camera_wb=True,
                no_auto_bright=True,
                output_bps=16,
                gamma=(1, 1),
                output_color=rawpy.ColorSpace.sRGB,
                demosaic_algorithm=rawpy.DemosaicAlgorithm.AHD if half else rawpy.DemosaicAlgorithm.DHT,
                highlight_mode=rawpy.HighlightMode.Blend,
                half_size=half,
            )
    except rawpy.LibRawFileUnsupportedError as e:
        raise LoadError(f"LibRaw doesn't support this file: {Path(path).name}") from e
    except rawpy.LibRawError as e:
        raise LoadError(f"LibRaw couldn't read {Path(path).name}: {e}") from e
    return rgb.astype(np.float32) / 65535.0


def _decode_standard(path: str) -> np.ndarray:
    suffix = Path(path).suffix.lower()
    try:
        if suffix in (".tif", ".tiff"):
            arr = cv2.imread(path, cv2.IMREAD_UNCHANGED)
            if arr is None:
                raise LoadError(f"couldn't read {Path(path).name}")
            if arr.ndim == 2:
                arr = np.stack([arr] * 3, axis=-1)
            arr = arr[..., 2::-1]  # OpenCV gives blue first, and an alpha channel last
            if arr.dtype == np.uint16:
                return srgb_decode(arr.astype(np.float32) / 65535.0)
            if arr.dtype == np.uint8:
                return uint8_srgb_to_linear(arr)
            raise LoadError(f"unsupported TIFF sample type {arr.dtype}")
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im)
            im = im.convert("RGB")
            return uint8_srgb_to_linear(np.asarray(im))
    except LoadError:
        raise
    except Exception as e:  # PIL raises several unrelated types for damaged files
        raise LoadError(f"couldn't read {Path(path).name}: {e}") from e


def load_image(path: str | os.PathLike, half: bool = False, baseline_ev: float | None = None) -> LoadedImage:
    """Open a photo. For a RAW, half=True is a fast half-resolution decode for first paint.

    A RAW's linear data is dark (a correctly exposed frame puts mid-grey near 0.18 of the
    sensor's range, not 0.5), so RAWs get an automatic "baseline" exposure, rounded to a
    quarter stop so it's stable between the half and full decodes. Pass baseline_ev to
    reuse the value from an earlier decode. JPEG/PNG/TIFF get none."""
    p = str(path)
    if not os.path.isfile(p):
        raise LoadError(f"no such file: {p}")
    if not is_supported(p):
        raise LoadError(f"unsupported file type: {Path(p).suffix or p}")
    if is_raw(p):
        lin = _decode_raw(p, half)
        if baseline_ev is None:
            baseline_ev = round(suggest_exposure(lin) * 4.0) / 4.0
        if baseline_ev:
            lin *= np.float32(2.0**baseline_ev)
        return LoadedImage(p, lin, raw=True, half_size=half, baseline_ev=float(baseline_ev))
    return LoadedImage(p, _decode_standard(p), raw=False, half_size=False)


def make_preview(linear: np.ndarray, max_edge: int) -> tuple[np.ndarray, float]:
    """Downscale (in linear light, which is the physically right place to do it).
    Returns (image, scale) where scale = new long edge / old long edge."""
    h, w, _ = linear.shape
    long_edge = max(h, w)
    if max_edge <= 0 or long_edge <= max_edge:
        return linear, 1.0
    s = max_edge / long_edge
    out = cv2.resize(linear, (max(int(round(w * s)), 1), max(int(round(h * s)), 1)), interpolation=cv2.INTER_AREA)
    return out, s


def load_thumbnail(path: str | os.PathLike, size: int = 160) -> np.ndarray:
    """A small uint8 RGB thumbnail, fast: the embedded JPEG for RAWs, draft decoding for JPEGs."""
    p = str(path)
    try:
        if is_raw(p):
            import rawpy

            with rawpy.imread(p) as raw:
                try:
                    th = raw.extract_thumb()
                    if th.format == rawpy.ThumbFormat.JPEG:
                        with Image.open(io.BytesIO(th.data)) as im:
                            im = ImageOps.exif_transpose(im).convert("RGB")
                            im.thumbnail((size, size))
                            return np.asarray(im)
                    if th.format == rawpy.ThumbFormat.BITMAP:
                        im = Image.fromarray(th.data).convert("RGB")
                        im.thumbnail((size, size))
                        return np.asarray(im)
                except rawpy.LibRawNoThumbnailError:
                    pass
            lin, _ = make_preview(_decode_raw(p, half=True), size)
            from .pipeline import srgb_encode, to_uint8

            return to_uint8(srgb_encode(lin))
        with Image.open(p) as im:
            im.draft("RGB", (size * 2, size * 2))
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((size, size))
            return np.asarray(im)
    except Exception:
        return np.full((size * 3 // 4, size, 3), 40, np.uint8)  # unreadable: a dark placeholder


def suggest_exposure(linear: np.ndarray) -> float:
    """An EV that puts the median brightness near a typical mid-tone. A starting point,
    not a verdict: it's wrong for a night street or a snow field, and says so by being
    one slider."""
    h, w, _ = linear.shape
    step = max(1, int(max(h, w) / 400))
    sample = linear[::step, ::step]
    y = sample @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    med = float(np.median(y))
    if med <= 1e-5:
        return 0.0
    return float(np.clip(np.log2(0.14 / med), -3.0, 3.0))
