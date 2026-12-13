# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
import numpy as np
from PIL import Image

from phosphor_photo.core import export, loader, pipeline as P
from phosphor_photo.core.edits import EditState


def _src(tmp_path):
    rng = np.random.default_rng(3)
    arr = (rng.random((60, 90, 3)) * 255).astype(np.uint8)
    p = tmp_path / "src.jpg"
    Image.fromarray(arr).save(p, quality=98, subsampling=0)
    return p


def test_jpeg_export_matches_render(tmp_path):
    src = _src(tmp_path)
    img = loader.load_image(src)
    st = EditState(exposure=0.5, saturation=20)
    out = export.export_image(img.linear, st, tmp_path / "o.jpg", export.ExportOptions("JPEG", quality=100))
    assert out.exists() and not list(tmp_path.glob("*.partial"))
    got = np.asarray(Image.open(out)).astype(np.float32) / 255
    want = P.render(img.linear, st)
    assert np.abs(got - want).mean() < 0.02  # JPEG loss only
    assert "icc_profile" in Image.open(out).info  # sRGB profile embedded


def test_sixteen_bit_formats(tmp_path):
    import cv2

    img = loader.load_image(_src(tmp_path))
    for fmt, name in (("PNG (16-bit)", "o.png"), ("TIFF (16-bit)", "o.tif")):
        out = export.export_image(img.linear, EditState(), tmp_path / name, export.ExportOptions(fmt))
        back = cv2.imread(str(out), cv2.IMREAD_UNCHANGED)
        assert back.dtype == np.uint16 and back.shape == (60, 90, 3)
        want = P.to_uint16(P.render(img.linear, EditState()))[..., ::-1]
        assert np.abs(back.astype(int) - want.astype(int)).max() <= 1


def test_resize_and_extension_fix(tmp_path):
    img = loader.load_image(_src(tmp_path))
    out = export.export_image(img.linear, EditState(), tmp_path / "small.png", export.ExportOptions("JPEG", long_edge=45))
    assert out.suffix == ".jpg"  # a JPEG export never keeps a .png name
    assert max(Image.open(out).size) == 45


def test_original_is_untouched(tmp_path):
    src = _src(tmp_path)
    before = src.read_bytes()
    img = loader.load_image(src)
    export.export_image(img.linear, EditState(exposure=1), tmp_path / "o.jpg", export.ExportOptions())
    assert src.read_bytes() == before


def test_metadata_copy_is_safe_without_exiftool(tmp_path, monkeypatch):
    monkeypatch.setattr(export.shutil, "which", lambda _: None)
    assert export.copy_metadata("a", "b") is False
