# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
import numpy as np
import pytest

from phosphor_photo.core.edits import LENS_FIELDS, LOOK_FIELDS, EditState, load_sidecar, save_sidecar
from phosphor_photo.core.export import ExportOptions, export_image
from phosphor_photo.core.pipeline import anamorphic_size, geometry_size, render


def img(w=60, h=40, v=0.18):
    return np.full((h, w, 3), v, np.float32)


@pytest.mark.parametrize(
    "squeeze,fmt,fit,expect",
    [
        (1.0, "ff", "width", (60, 40)),
        (2.0, "ff", "width", (120, 40)),
        (2.0, "ff", "height", (60, 20)),
        (1.33, "ff", "width", (80, 40)),
        (1.0, "s35_crop", "width", (40, 27)),
        (2.0, "s35_crop", "width", (80, 27)),
        (2.0, "s35_native", "width", (120, 40)),  # already cropped in camera: nothing is cut
    ],
)
def test_output_size(squeeze, fmt, fit, expect):
    st = EditState(squeeze=squeeze, ana_format=fmt, ana_fit=fit)
    assert anamorphic_size(60, 40, st) == expect
    h, w = render(img(), st).shape[:2]
    assert (w, h) == expect


def test_desqueeze_happens_before_rotation():
    st = EditState(squeeze=2.0, rotate=1)
    assert geometry_size(60, 40, st) == (40, 120)
    assert render(img(), st).shape[:2] == (120, 40)


def test_a_squeezed_square_comes_back_square():
    # a 2x lens records a 20x20 square as 10 wide x 20 tall
    a = np.zeros((40, 60, 3), np.float32)
    a[10:30, 25:35] = 1.0
    out = render(a, EditState(squeeze=2.0))
    ys, xs = np.nonzero(out[..., 1] > 0.5)
    w, h = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
    assert abs(w - h) <= 2


def test_s35_crop_keeps_the_centre():
    a = np.zeros((40, 60, 3), np.float32)
    a[:, :10] = 1.0  # vignetted edge outside the S35 area
    a[18:22, 28:32] = 0.5  # the subject in the middle
    out = render(a, EditState(ana_format="s35_crop"))
    assert out[:, :2].max() < 0.1  # the edge is gone
    assert out.max() > 0.4  # the subject survived


def test_no_negative_values_after_stretch():
    a = np.zeros((40, 60, 3), np.float32)
    a[:, ::2] = 1.0  # worst case for bicubic ringing
    from phosphor_photo.core.pipeline import apply_anamorphic

    assert apply_anamorphic(a, EditState(squeeze=1.8)).min() >= 0.0


def test_lens_settings_are_validated_and_saved_but_not_part_of_a_look(tmp_path):
    for f in LENS_FIELDS:
        assert f not in LOOK_FIELDS
    bad = EditState.from_dict({"squeeze": 9, "ana_format": "imax", "ana_fit": "sideways"})
    assert (bad.squeeze, bad.ana_format, bad.ana_fit) == (1.0, "ff", "width")
    assert EditState.from_dict({"squeeze": float("nan")}).squeeze == 1.0
    photo = tmp_path / "p.rw2"
    photo.write_bytes(b"x")
    save_sidecar(photo, EditState(squeeze=1.6, ana_format="s35_crop", ana_fit="height"))
    back = load_sidecar(photo)
    assert (back.squeeze, back.ana_format, back.ana_fit) == (1.6, "s35_crop", "height")


def test_export_long_edge_means_the_finished_picture(tmp_path):
    st = EditState(squeeze=2.0)
    out = export_image(img(), st, tmp_path / "o.png", ExportOptions(fmt="PNG (16-bit)", long_edge=60))
    import cv2

    h, w = cv2.imread(str(out), cv2.IMREAD_UNCHANGED).shape[:2]
    assert abs(max(w, h) - 60) <= 1 and abs(w / h - 3.0) < 0.1
