# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
import json
import os
import shutil
import subprocess

import cv2
import numpy as np
import pytest
from PIL import Image

from phosphor_photo.core import crop, pipeline
from phosphor_photo.core.edits import EditState
from phosphor_photo.core.export import ExportOptions, copy_metadata, export_image, free_name

W, H = 600, 400


@pytest.mark.parametrize("handle", ["n", "s", "e", "w", "ne", "nw", "se", "sw"])
@pytest.mark.parametrize("aspect", [None, 1.0, 2.39, 1 / 2.39])
def test_resizing_never_leaves_the_picture_or_loses_its_shape(handle, aspect):
    rng = np.random.default_rng(1)
    for _ in range(200):
        start = crop.fit_aspect(aspect or 1.5, W, H) if aspect else (100, 80, 300, 200)
        x, y, w, h = crop.resize(start, handle, *(rng.uniform(-200, 800, 2)), W, H, aspect, 12)
        assert x >= -1e-6 and y >= -1e-6 and x + w <= W + 1e-6 and y + h <= H + 1e-6
        assert w > 5 and h > 4
        if aspect:
            assert w / h == pytest.approx(aspect, rel=1e-6)


def test_locked_shapes():
    assert crop.locked_aspect("free", W, H) is None
    assert crop.locked_aspect("original", W, H) == pytest.approx(1.5)
    assert crop.locked_aspect("2.39", W, H, portrait=True) == pytest.approx(1 / 2.39)
    x, y, w, h = crop.fit_aspect(1.0, W, H, (0, 0))
    assert (x, y, w, h) == (0, 0, 400, 400)


def picture():
    rng = np.random.default_rng(3)
    small = rng.uniform(0.2, 0.9, (8, 12, 3)).astype(np.float32)
    return np.clip(cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC), 0.1, 1)


@pytest.mark.parametrize("angle", [-20, -3.3, 0.5, 20])
def test_straightening_leaves_no_blank_corners(angle):
    st = EditState()
    st.angle = angle
    out = pipeline.apply_geometry(np.full((H, W, 3), 0.5, np.float32), st)
    assert out.shape[:2] == pipeline.geometry_size(W, H, st)[::-1]
    assert np.allclose(out, 0.5, atol=1e-3)


@pytest.mark.parametrize("tilt", [4.0, -7.0, 86.0])
def test_a_drawn_line_comes_out_level(tilt):
    a = np.radians(tilt)
    img = np.zeros((H, W, 3), np.float32)
    c, d = np.array([W / 2, H / 2]), np.array([np.cos(a), np.sin(a)])
    p, q = c - 400 * d, c + 400 * d
    cv2.line(img, tuple(int(v) for v in p), tuple(int(v) for v in q), (1, 1, 1), 3)
    st = EditState()
    st.angle = crop.level_angle(*d)
    out = pipeline.apply_geometry(img, st)[..., 0]
    ys, xs = np.nonzero(out > 0.5)
    spread = min(np.ptp(ys), np.ptp(xs))
    assert spread <= 6


def test_crop_is_exactly_that_part():
    img = picture()
    st = EditState()
    st.crop = [0.25, 0.5, 0.5, 0.25]
    out = pipeline.apply_geometry(img, st)
    assert np.allclose(out, img[200:300, 150:450], atol=1e-5)


@pytest.mark.parametrize("op", ["cw", "ccw", "h", "v"])
def test_turning_and_mirroring_keep_the_same_part(op):
    img = picture()
    st = EditState()
    st.angle, st.crop = 6.0, [0.1, 0.3, 0.4, 0.5]
    before = pipeline.apply_geometry(img, st)
    if op in ("cw", "ccw"):
        st.rotate = 1 if op == "cw" else 3
        st.crop = crop.turned(st.crop, op == "cw")
        want = np.rot90(before, -1 if op == "cw" else 1)
    else:
        setattr(st, f"flip_{op}", True)
        st.angle = -st.angle
        st.crop = crop.mirrored(st.crop, op == "h")
        want = before[:, ::-1] if op == "h" else before[::-1]
    got = pipeline.apply_geometry(img, st)
    hh, ww = min(got.shape[0], want.shape[0]), min(got.shape[1], want.shape[1])
    assert abs(got.shape[0] - want.shape[0]) <= 1 and abs(got.shape[1] - want.shape[1]) <= 1
    assert np.abs(got[:hh, :ww] - want[:hh, :ww]).max() < 0.03


@pytest.mark.parametrize("bad", [[0, 0, 0, 0], [2, 0, 1, 1], ["x", 0, 1, 1], [0, 0, float("nan"), 1], None, [0, 0, 1]])
def test_a_broken_crop_in_a_sidecar_is_ignored_or_made_safe(bad):
    st = EditState.from_dict({"crop": bad, "angle": 900, "crop_ratio": "nonsense"})
    w, h = pipeline.geometry_size(W, H, st)
    assert w >= 1 and h >= 1 and abs(st.angle) <= 20 and st.crop_ratio == "free"
    assert pipeline.apply_geometry(picture(), st).size


def test_free_name(tmp_path):
    (tmp_path / "a.jpg").touch()
    (tmp_path / "a-2.jpg").touch()
    assert free_name(tmp_path, "a", ".jpg").name == "a-3.jpg"


needs_exiftool = pytest.mark.skipif(shutil.which("exiftool") is None, reason="exiftool not installed")


@needs_exiftool
@pytest.mark.parametrize("mode", ["no_gps", "all", "none"])
def test_export_metadata(tmp_path, mode):
    src = tmp_path / "src.jpg"
    Image.fromarray((picture() * 255).astype(np.uint8)).save(src)
    thumb = tmp_path / "t.jpg"
    Image.new("RGB", (160, 120), "red").save(thumb)
    subprocess.run(
        ["exiftool", "-q", "-overwrite_original", "-Artist=Dennis", "-Model=DC-S5M2X", "-GPSLatitude=36.1", "-GPSLatitudeRef=N",
         "-GPSLongitude=78.6", "-GPSLongitudeRef=W", "-XMP-exif:GPSLatitude=36.1", "-XMP-photoshop:City=Stem", "-IPTC:City=Stem", "-IPTC:Country-PrimaryLocationName=USA", "-Orientation#=6",
         f"-ThumbnailImage<={thumb}", str(src)],
        check=True,
    )  # fmt: skip
    dest = tmp_path / "out.jpg"
    export_image(picture(), EditState(), str(dest), ExportOptions(metadata=mode), source_path=str(src))
    tags = json.loads(subprocess.run(["exiftool", "-j", "-n", str(dest)], capture_output=True, check=True).stdout)[0]
    assert "ThumbnailImage" not in tags and "PreviewImage" not in tags
    assert ("Model" in tags) == (mode != "none")
    assert any(k.startswith("GPS") for k in tags) == (mode == "all"), [k for k in tags if "GPS" in k]
    assert any("City" in k or "Country" in k for k in tags) == (mode == "all")
    assert tags.get("Orientation", 1) == 1


def test_no_metadata_is_not_an_error(tmp_path):
    assert copy_metadata("nope", "nope", "none") is False


@needs_exiftool
@pytest.mark.skipif("PHOSPHOR_TEST_RAW" not in os.environ, reason="needs a real RAW file")
def test_a_cameras_private_notes_stay_out_by_default(tmp_path):
    for mode in ("no_gps", "all"):
        dest = tmp_path / f"{mode}.jpg"
        Image.new("RGB", (64, 64)).save(dest)
        assert copy_metadata(os.environ["PHOSPHOR_TEST_RAW"], str(dest), mode)
        out = subprocess.run(["exiftool", "-G1", "-s", str(dest)], capture_output=True, text=True, check=True).stdout
        assert ("InternalSerialNumber" in out) == (mode == "all")
        assert "Model" in out and "LensModel" in out
