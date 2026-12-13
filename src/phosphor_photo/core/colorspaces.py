# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Camera log encodings. For now: Panasonic V-Log / V-Gamut.

V-Log's curve and V-Gamut's primaries are published by Panasonic ("V-Log/V-Gamut
Reference Manual"). The curve constants below are from that document; the gamut matrix is
*computed* from the published primaries rather than copied as a table of numbers, so a
typo can't hide in it. tests/test_colorspaces.py checks the curve against Panasonic's own
reference points (0% -> 0.125, 18% grey -> 0.4233).

The editing space is still linear with sRGB / Rec.709 primaries, so V-Gamut colours that
fall outside it are clipped after conversion. A wide-gamut working space is on the roadmap.
"""

from __future__ import annotations

import numpy as np

# ---- V-Log curve: scene-linear reflectance (0.18 = 18% grey) <-> code value
_CUT_LIN = 0.01
_CUT_LOG = 0.181
_B, _C, _D = 0.00873, 0.241514, 0.598206


def vlog_decode(v: np.ndarray) -> np.ndarray:
    """V-Log code values -> scene-linear reflectance (0.18 = 18% grey)."""
    v = np.asarray(v, dtype=np.float32)
    lin = np.where(v < _CUT_LOG, (v - 0.125) / 5.6, np.power(10.0, (v - _D) / _C) - _B)
    return lin.astype(np.float32)


def vlog_encode(lin: np.ndarray) -> np.ndarray:
    lin = np.asarray(lin, dtype=np.float32)
    v = np.where(lin < _CUT_LIN, 5.6 * lin + 0.125, _C * np.log10(np.maximum(lin, 0.0) + _B) + _D)
    return v.astype(np.float32)


# ---- gamut: matrices from chromaticities
_D65 = (0.3127, 0.3290)
_REC709 = ((0.640, 0.330), (0.300, 0.600), (0.150, 0.060))
_VGAMUT = ((0.730, 0.280), (0.165, 0.840), (0.100, -0.030))


def _rgb_to_xyz(prims, white) -> np.ndarray:
    xy = np.array(prims, dtype=np.float64)
    cols = np.stack([xy[:, 0] / xy[:, 1], np.ones(3), (1 - xy[:, 0] - xy[:, 1]) / xy[:, 1]])  # XYZ of each primary, Y=1
    w = np.array([white[0] / white[1], 1.0, (1 - white[0] - white[1]) / white[1]])
    scale = np.linalg.solve(cols, w)
    return cols * scale


VGAMUT_TO_REC709 = (np.linalg.inv(_rgb_to_xyz(_REC709, _D65)) @ _rgb_to_xyz(_VGAMUT, _D65)).astype(np.float32)

INPUT_SPACES = {
    "srgb": "sRGB / Rec.709 (ordinary photo)",
    "vlog": "Panasonic V-Log / V-Gamut",
}


def vlog_image_to_linear709(code: np.ndarray) -> np.ndarray:
    """An image whose values are V-Log code values (0..1) -> linear Rec.709/sRGB-primaries light.
    Out-of-gamut colours come out negative and are clipped to 0; highlights above 1 are kept."""
    lin = vlog_decode(code)
    out = lin @ VGAMUT_TO_REC709.T
    return np.maximum(out, 0.0).astype(np.float32)
