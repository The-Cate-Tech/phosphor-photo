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


def test_camera_held_sideways_stretches_the_height():
    st = EditState(squeeze=2.0)
    assert anamorphic_size(40, 60, st) == (40, 120)
    assert render(img(40, 60), st).shape[:2] == (120, 40)
    assert anamorphic_size(40, 60, EditState(squeeze=2.0, ana_fit="height")) == (20, 60)
    assert anamorphic_size(40, 60, EditState(squeeze=2.0, ana_format="s35_crop")) == (27, 80)
    # the same photo turned by hand instead of by the camera ends up the same shape
    assert geometry_size(60, 40, EditState(squeeze=2.0, rotate=1)) == anamorphic_size(40, 60, st)


def test_squeezed_side_can_be_chosen_by_hand():
    assert anamorphic_size(40, 60, EditState(squeeze=2.0, ana_axis="horizontal")) == (80, 60)
    assert anamorphic_size(60, 40, EditState(squeeze=2.0, ana_axis="vertical")) == (60, 80)
    assert EditState.from_dict({"ana_axis": "diagonal"}).ana_axis == "auto"


@pytest.mark.parametrize("orientation", [1, 3, 6, 8])
def test_round_subject_stays_round_from_a_jpeg_in_any_orientation(tmp_path, orientation):
    import cv2
    from PIL import Image

    from phosphor_photo.core.loader import load_image

    a = np.zeros((400, 600, 3), np.uint8)
    cv2.ellipse(a, (300, 200), (50, 100), 0, 0, 360, (255, 255, 255), -1)  # a circle through a 2x lens
    exif = Image.Exif()
    exif[274] = orientation
    p = tmp_path / "shot.jpg"
    Image.fromarray(a).save(p, quality=95, exif=exif)
    lin = load_image(p).linear
    assert (lin.shape[0] > lin.shape[1]) == (orientation in (6, 8))
    ys, xs = np.nonzero(render(lin, EditState(squeeze=2.0))[..., 1] > 0.5)
    assert abs((xs.max() - xs.min()) - (ys.max() - ys.min())) <= 4


@pytest.mark.parametrize("orientation,portrait", [(1, False), (6, True), (8, True)])
def test_raw_shot_sideways_is_desqueezed_along_its_height(tmp_path, orientation, portrait):
    import struct
    from pathlib import Path

    from phosphor_photo.core.loader import load_image

    data = bytearray((Path(__file__).parent / "data" / "synthetic.dng").read_bytes())
    e = "<" if data[:2] == b"II" else ">"
    ifd = struct.unpack_from(e + "I", data, 4)[0]
    n = struct.unpack_from(e + "H", data, ifd)[0]
    at = [ifd + 2 + 12 * i for i in range(n) if struct.unpack_from(e + "H", data, ifd + 2 + 12 * i)[0] == 274]
    if not at:
        pytest.skip("the sample DNG has no orientation tag")
    struct.pack_into(e + "H", data, at[0] + 8, orientation)
    p = tmp_path / "s.dng"
    p.write_bytes(data)
    lin = load_image(p).linear
    h, w = lin.shape[:2]
    assert (h > w) == portrait
    out = render(lin, EditState(squeeze=2.0))
    assert out.shape[:2] == ((2 * h, w) if portrait else (h, 2 * w))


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
