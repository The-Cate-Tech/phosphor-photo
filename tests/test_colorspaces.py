# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
import numpy as np

from phosphor_photo.core import colorspaces as C
from phosphor_photo.core.edits import EditState, LOOK_FIELDS
from phosphor_photo.core.pipeline import render, srgb_decode


def test_vlog_reference_points():
    # Panasonic V-Log manual: 0% -> 0.125, 18% grey -> 0.423, 90% white -> 0.588
    assert abs(float(C.vlog_encode(np.float32(0.0))) - 0.125) < 1e-4
    assert abs(float(C.vlog_encode(np.float32(0.18))) - 0.4233) < 5e-4
    assert abs(float(C.vlog_encode(np.float32(0.90))) - 0.5881) < 5e-4


def test_vlog_roundtrip():
    x = np.array([0.0, 0.005, 0.01, 0.18, 0.9, 4.0], np.float32)
    assert np.allclose(C.vlog_decode(C.vlog_encode(x)), x, atol=1e-5)


def test_vgamut_matrix_keeps_white():
    out = C.VGAMUT_TO_REC709 @ np.ones(3, np.float32)
    assert np.allclose(out, 1.0, atol=1e-4)


def test_vlog_input_renders_grey_card_as_mid_grey():
    code = np.full((8, 8, 3), 0.4233, np.float32)  # 18% grey as V-Log code values
    linear = srgb_decode(code)  # what the loader hands over for an 8-bit file
    st = EditState(input_space="vlog")
    out = render(linear, st)
    assert abs(float(out.mean()) - 0.461) < 0.01  # sRGB code of 18% grey


def test_input_space_is_not_part_of_a_look_and_is_validated():
    assert "input_space" not in LOOK_FIELDS
    assert EditState.from_dict({"input_space": "bogus"}).input_space == "srgb"
    assert EditState.from_dict({"input_space": "vlog"}).input_space == "vlog"
