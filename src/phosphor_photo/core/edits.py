# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The edit stack: every adjustment as plain data, saved next to the photo.

Nothing here touches pixels. An EditState is a bag of numbers; the pipeline turns
(image, EditState) into a picture. The original file is never written to. The state
is saved as a small JSON "sidecar" named <photo>.phph beside it.
"""

from __future__ import annotations

import copy
import json
import os
from dataclasses import dataclass, field, fields, asdict
from pathlib import Path

from .crop import RATIO_KEYS

SIDECAR_SUFFIX = ".phph"
SIDECAR_VERSION = 1

HSL_BANDS = ["Red", "Orange", "Yellow", "Green", "Aqua", "Blue", "Purple", "Magenta"]
HSL_CENTERS = [0.0, 30.0, 60.0, 120.0, 180.0, 240.0, 270.0, 300.0]

# A wheel is (x, y, luminance): x,y on the colour disc in [-1, 1], luminance in [-100, 100].
Wheel = tuple


def _wheel() -> list:
    return [0.0, 0.0, 0.0]


def _bands() -> list:
    return [0.0] * len(HSL_BANDS)


def _full_frame() -> list:
    return [0.0, 0.0, 1.0, 1.0]


def _curve() -> list:
    return [[0.0, 0.0], [1.0, 1.0]]


@dataclass
class EditState:
    # ---- geometry
    rotate: int = 0  # quarter turns clockwise, 0..3
    flip_h: bool = False
    flip_v: bool = False
    angle: float = 0.0  # straighten, degrees clockwise, -20..20
    crop: list = field(default_factory=_full_frame)  # x, y, w, h as fractions of the straightened picture
    crop_ratio: str = "free"  # the shape the crop frame is locked to (core/crop.py)

    # ---- what the file's pixel values mean ("srgb" or "vlog"); a property of the photo, not of a look
    input_space: str = "srgb"

    # ---- anamorphic lens: a property of the lens and the photo, not of a look
    lens: str = ""  # name picked from the lens list; a label only, squeeze is what counts
    squeeze: float = 1.0  # the lens's squeeze factor; 1.0 = off
    ana_format: str = "ff"  # "ff" | "s35_crop" (S35 area of a full-frame file) | "s35_native" (already cropped)
    ana_fit: str = "width"  # "width" = stretch the squeezed side, "height" = shrink the other side
    ana_axis: str = "auto"  # which side was squeezed: "auto" (the long one) | "horizontal" | "vertical"

    # ---- light
    exposure: float = 0.0  # EV, -5..5
    contrast: float = 0.0  # -100..100
    highlights: float = 0.0
    shadows: float = 0.0
    whites: float = 0.0
    blacks: float = 0.0

    # ---- colour
    temp: float = 0.0  # relative blue<->amber, -100..100 (not Kelvin)
    tint: float = 0.0  # relative green<->magenta
    vibrance: float = 0.0
    saturation: float = 0.0

    # ---- HSL, one value per band in HSL_BANDS
    hsl_hue: list = field(default_factory=_bands)
    hsl_sat: list = field(default_factory=_bands)
    hsl_lum: list = field(default_factory=_bands)

    # ---- grading wheels (lift / gamma / gain)
    lift: list = field(default_factory=_wheel)
    gamma: list = field(default_factory=_wheel)
    gain: list = field(default_factory=_wheel)

    # ---- tone curve, control points in [0,1]
    curve: list = field(default_factory=_curve)

    # ---- LUT, by name in the LUT library ("" = none)
    lut: str = ""
    lut_strength: float = 100.0  # 0..100

    # ---- detail
    nr_luma: float = 0.0  # 0..100
    nr_chroma: float = 0.0  # 0..100
    sharpen_amount: float = 0.0  # 0..150
    sharpen_radius: float = 1.0  # px at full size, 0.5..3
    clarity: float = 0.0  # -100..100

    # ---- effects
    vignette: float = 0.0  # -100 (dark) .. 100 (light)
    vignette_midpoint: float = 50.0  # 0..100
    vignette_feather: float = 50.0  # 0..100

    # -------------------------------------------------------------- helpers
    def copy(self) -> "EditState":
        return copy.deepcopy(self)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "EditState":
        """Tolerant loader: unknown keys are ignored, missing ones keep their default,
        and wrong-shaped values fall back to the default instead of crashing a session."""
        base = cls()
        for f in fields(cls):
            if f.name not in data:
                continue
            value = data[f.name]
            default = getattr(base, f.name)
            try:
                if isinstance(default, bool):
                    setattr(base, f.name, bool(value))
                elif isinstance(default, int):
                    setattr(base, f.name, int(value))
                elif isinstance(default, float):
                    setattr(base, f.name, float(value))
                elif isinstance(default, str):
                    setattr(base, f.name, str(value))
                elif isinstance(default, list):
                    if f.name == "crop":
                        x, y, w, h = (float(v) for v in value)
                        if 0 <= x < 1 and 0 <= y < 1 and 0.001 <= w <= 1 and 0.001 <= h <= 1 and x + w <= 1.0001 and y + h <= 1.0001:
                            base.crop = [x, y, min(w, 1 - x), min(h, 1 - y)]
                    elif f.name == "curve":
                        pts = [[float(p[0]), float(p[1])] for p in value]
                        if len(pts) >= 2:
                            setattr(base, f.name, pts)
                    else:
                        vals = [float(v) for v in value]
                        if len(vals) == len(default):
                            setattr(base, f.name, vals)
            except (TypeError, ValueError, IndexError):
                continue
        base.rotate %= 4
        if not (-ANGLE_MAX <= base.angle <= ANGLE_MAX):  # also catches NaN
            base.angle = 0.0
        if base.crop_ratio not in RATIO_KEYS:
            base.crop_ratio = "free"
        if base.input_space not in ("srgb", "vlog"):
            base.input_space = "srgb"
        if not (1.0 <= base.squeeze <= SQUEEZE_MAX):  # also catches NaN
            base.squeeze = 1.0
        base.squeeze = round(base.squeeze, 3)
        if base.ana_format not in ANA_FORMATS:
            base.ana_format = "ff"
        if base.ana_fit not in ANA_FITS:
            base.ana_fit = "width"
        base.lens = base.lens[:80] if isinstance(base.lens, str) else ""
        if base.ana_axis not in ANA_AXES:
            base.ana_axis = "auto"
        return base

    def is_default(self) -> bool:
        return self.to_dict() == EditState().to_dict()

    def changed_fields(self) -> list[str]:
        d0 = EditState().to_dict()
        return [k for k, v in self.to_dict().items() if v != d0[k]]


# ------------------------------------------------------------------ sidecar files
def sidecar_path(photo: str | os.PathLike) -> Path:
    p = Path(photo)
    return p.with_name(p.name + SIDECAR_SUFFIX)


def save_sidecar(photo: str | os.PathLike, state: EditState) -> Path | None:
    """Write the sidecar atomically. A photo with no edits gets no sidecar (and loses an
    old one), so folders stay clean. Returns the path written, or None."""
    path = sidecar_path(photo)
    if state.is_default():
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        return None
    payload = {"app": "phosphor-photo", "version": SIDECAR_VERSION, "edits": state.to_dict()}
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    os.replace(tmp, path)
    return path


def load_sidecar(photo: str | os.PathLike) -> EditState:
    path = sidecar_path(photo)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return EditState.from_dict(payload.get("edits", {}))
    except (FileNotFoundError, ValueError, AttributeError, OSError):
        return EditState()


# Fields that make up a "look" you can copy between photos (everything except geometry).
CROP_FIELDS = ("angle", "crop", "crop_ratio")
ANGLE_MAX = 20.0
LENS_FIELDS = ("lens", "squeeze", "ana_format", "ana_fit", "ana_axis")
ANA_AXES = ("auto", "horizontal", "vertical")
ANA_FORMATS = ("ff", "s35_crop", "s35_native")
ANA_FITS = ("width", "height")
SQUEEZE_MAX = 2.5

LOOK_FIELDS = [f.name for f in fields(EditState) if f.name not in ("rotate", "flip_h", "flip_v", "input_space", *CROP_FIELDS, *LENS_FIELDS)]


def apply_look(target: EditState, source: EditState) -> EditState:
    """Copy source's look (all non-geometry edits) onto a copy of target."""
    out = target.copy()
    for name in LOOK_FIELDS:
        setattr(out, name, copy.deepcopy(getattr(source, name)))
    return out
