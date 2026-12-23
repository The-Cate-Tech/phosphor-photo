# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
import os
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from phosphor_photo.core import loader

DNG = Path(__file__).parent / "data" / "synthetic.dng"


def test_extension_tables():
    assert loader.is_raw("a.RW2") and loader.is_raw("b.dng") and loader.is_raw("c.NEF")
    assert not loader.is_raw("d.jpg")
    assert loader.is_supported("x.JPEG") and not loader.is_supported("x.gif")
    assert loader.TESTED_RAW == {".rw2", ".dng"}


def test_dng_decodes_linear_and_ramps():
    img = loader.load_image(DNG)
    assert img.raw and img.linear.shape == (64, 96, 3) and img.linear.dtype == np.float32
    assert 0.0 <= img.linear.min() and img.linear.max() <= 1.0
    left, right = img.linear[:, :8].mean(), img.linear[:, -8:].mean()
    assert right > left * 3  # the ramp survives decoding


def test_raw_gets_a_stable_baseline_but_jpeg_does_not(tmp_path):
    half = loader.load_image(DNG, half=True)
    full = loader.load_image(DNG, half=False)
    assert half.baseline_ev * 4 == round(half.baseline_ev * 4)  # quarter-stop steps
    assert abs(half.baseline_ev - full.baseline_ev) <= 0.25  # half and full decodes agree
    again = loader.load_image(DNG, baseline_ev=half.baseline_ev)
    assert again.baseline_ev == half.baseline_ev
    forced = loader.load_image(DNG, baseline_ev=0.0)
    assert forced.baseline_ev == 0.0
    ratio = float(full.linear.mean() / forced.linear.mean())
    assert abs(np.log2(ratio) - full.baseline_ev) < 0.05  # the baseline is exactly 2**ev
    Image.fromarray(np.full((8, 8, 3), 100, np.uint8)).save(tmp_path / "j.jpg")
    assert loader.load_image(tmp_path / "j.jpg").baseline_ev == 0.0


def test_dng_half_size_is_half():
    full = loader.load_image(DNG, half=False)
    half = loader.load_image(DNG, half=True)
    assert half.half_size and half.linear.shape[:2] == (32, 48) and full.linear.shape[:2] == (64, 96)


def test_dng_thumbnail_and_exposure_suggestion():
    th = loader.load_thumbnail(DNG, 64)
    assert th.dtype == np.uint8 and th.shape[2] == 3 and max(th.shape[:2]) <= 64
    ev = loader.suggest_exposure(loader.load_image(DNG).linear)
    assert -3 <= ev <= 3


def test_jpeg_decodes_to_linear(tmp_path):
    arr = np.full((20, 30, 3), 128, np.uint8)
    p = tmp_path / "a.jpg"
    Image.fromarray(arr).save(p, quality=100, subsampling=0)
    img = loader.load_image(p)
    assert not img.raw and img.linear.shape == (20, 30, 3)
    assert abs(img.linear.mean() - 0.2159) < 0.01  # sRGB 128 is ~21.6% linear


def test_jpeg_orientation_is_applied(tmp_path):
    im = Image.new("RGB", (40, 20), (255, 0, 0))
    exif = Image.Exif()
    exif[0x0112] = 6  # rotate 90 CW to display
    p = tmp_path / "rot.jpg"
    im.save(p, exif=exif)
    assert loader.load_image(p).linear.shape[:2] == (40, 20)


def test_png_and_16bit_tiff(tmp_path):
    import cv2

    Image.fromarray(np.full((8, 8, 3), 255, np.uint8)).save(tmp_path / "w.png")
    assert abs(loader.load_image(tmp_path / "w.png").linear.mean() - 1.0) < 1e-5
    arr16 = np.full((8, 8, 3), 65535, np.uint16)
    cv2.imwrite(str(tmp_path / "w.tif"), arr16)
    assert abs(loader.load_image(tmp_path / "w.tif").linear.mean() - 1.0) < 1e-4


def test_errors_are_friendly(tmp_path):
    with pytest.raises(loader.LoadError, match="no such file"):
        loader.load_image(tmp_path / "nope.jpg")
    (tmp_path / "x.gif").write_bytes(b"GIF89a")
    with pytest.raises(loader.LoadError, match="unsupported"):
        loader.load_image(tmp_path / "x.gif")
    (tmp_path / "bad.jpg").write_bytes(b"not a jpeg")
    with pytest.raises(loader.LoadError):
        loader.load_image(tmp_path / "bad.jpg")
    (tmp_path / "bad.rw2").write_bytes(b"not a raw file at all" * 10)
    with pytest.raises(loader.LoadError):
        loader.load_image(tmp_path / "bad.rw2")
    assert loader.load_thumbnail(tmp_path / "bad.jpg", 64).shape[2] == 3  # placeholder, no crash


def test_preview_downscale_in_linear_light():
    img = np.zeros((100, 200, 3), np.float32)
    img[:, ::2] = 1.0  # fine black/white stripes average to 0.5 *linear*
    small, s = loader.make_preview(img, 100)
    assert small.shape[:2] == (50, 100) and s == 0.5
    assert abs(small.mean() - 0.5) < 0.02
    same, s1 = loader.make_preview(img, 4000)
    assert same is img and s1 == 1.0


@pytest.mark.skipif(not os.environ.get("PHOSPHOR_TEST_RAW"), reason="set PHOSPHOR_TEST_RAW to a real RAW file")
def test_real_raw_file():
    p = os.environ["PHOSPHOR_TEST_RAW"]
    half = loader.load_image(p, half=True)
    full = loader.load_image(p)
    assert full.linear.shape[0] >= half.linear.shape[0] * 2 - 2
    assert 0.001 < full.linear.mean() < 0.9


@pytest.mark.parametrize("bits", [8, 16])
@pytest.mark.parametrize("channels", [3, 4])
def test_tiff_colours_come_out_in_the_right_order(tmp_path, bits, channels):
    import cv2

    rgb = np.array([1.0, 0.5, 0.0, 1.0][:channels])
    dtype = np.uint8 if bits == 8 else np.uint16
    px = np.tile((rgb * np.iinfo(dtype).max).astype(dtype), (8, 8, 1))
    order = [2, 1, 0, 3][:channels]
    cv2.imwrite(str(tmp_path / "c.tif"), px[..., order])
    r, g, b = loader.load_image(tmp_path / "c.tif").linear[0, 0]
    assert r == pytest.approx(1, abs=1e-3) and 0.1 < g < 0.4 and b == pytest.approx(0, abs=1e-3)
