# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
import numpy as np
import pytest

from phosphor_photo.core import lut as L


def test_identity_lut_is_identity(gradient):
    out = L.apply_lut(gradient, L.identity_lut(17))
    assert np.abs(out - gradient).max() < 1e-5


def test_cube_roundtrip(tmp_path):
    lut = L.identity_lut(5)
    lut.table[..., 0] *= 0.5  # halve red
    L.write_cube(lut, tmp_path / "half_red.cube")
    back = L.load_cube(tmp_path / "half_red.cube")
    assert back.kind == "3d" and back.size == 5
    assert np.allclose(back.table, lut.table, atol=1e-5)


def test_red_index_runs_fastest():
    """In .cube data the 2nd line is r=1/(N-1), g=0, b=0 -- guards the axis order."""
    n = 2
    lines = ["LUT_3D_SIZE 2"]
    for b in range(n):
        for g in range(n):
            for r in range(n):
                lines.append(f"{r} {g} {b}")
    lut = L.parse_cube("\n".join(lines))
    # table is [b][g][r]; entry [0][0][1] must be (r=1,g=0,b=0)
    assert tuple(lut.table[0, 0, 1]) == (1.0, 0.0, 0.0)
    assert tuple(lut.table[1, 0, 0]) == (0.0, 0.0, 1.0)


def test_swap_red_blue_lut_swaps_channels():
    lut = L.identity_lut(9)
    lut.table = lut.table[..., ::-1].copy()  # output (b,g,r)
    img = np.array([[[1.0, 0.0, 0.0], [0.2, 0.5, 0.9]]], np.float32)
    out = L.apply_lut(img, lut)
    assert np.allclose(out[0, 0], [0, 0, 1], atol=1e-5)
    assert np.allclose(out[0, 1], [0.9, 0.5, 0.2], atol=1e-5)


def test_1d_lut_inverts():
    n = 11
    ramp = np.linspace(1, 0, n, dtype=np.float32)
    lut = L.parse_cube(f"LUT_1D_SIZE {n}\n" + "\n".join(f"{v} {v} {v}" for v in ramp))
    out = L.apply_lut(np.full((2, 2, 3), 0.25, np.float32), lut)
    assert np.allclose(out, 0.75, atol=1e-5)


def test_domain_and_comments_and_title():
    text = '# c\nTITLE "Warm"\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\nLUT_3D_SIZE 2\n' + "\n".join(
        f"{r} {g} {b}" for b in (0, 1) for g in (0, 1) for r in (0, 1)
    )
    assert L.parse_cube(text).name == "Warm"


@pytest.mark.parametrize(
    "text",
    ["", "LUT_3D_SIZE 2\n0 0 0", "LUT_1D_SIZE 3\n0 0 0\n1 1 1", "LUT_3D_SIZE 2\nLUT_1D_SIZE 2\n0 0 0"],
)
def test_bad_cubes_raise(text):
    with pytest.raises(L.LutError):
        L.parse_cube(text)


def test_out_of_range_input_is_clamped():
    out = L.apply_lut(np.array([[[-1.0, 2.0, 0.5]]], np.float32), L.identity_lut(5))
    assert np.allclose(out[0, 0], [0, 1, 0.5], atol=1e-5)


def test_library_import_and_name_safety(tmp_path):
    src = tmp_path / "mine.cube"
    L.write_cube(L.identity_lut(3), src)
    name = L.import_lut(src)
    assert name == "mine.cube" and name in L.list_library()
    assert L.get_lut(name) is not None
    assert L.get_lut("../../etc/passwd") is None  # sidecar-supplied names can't escape
    assert L.get_lut("missing.cube") is None
    bad = tmp_path / "bad.cube"
    bad.write_text("nonsense")
    with pytest.raises(ValueError):
        L.import_lut(bad)
    assert "bad.cube" not in L.list_library()


def test_large_image_chunking(tmp_path):
    img = np.random.default_rng(0).random((900, 900, 3), dtype=np.float32)  # > one chunk
    out = L.apply_lut(img, L.identity_lut(9))
    assert np.abs(out - img).max() < 1e-4


def test_find_cubes_skips_hidden_and_respects_limits(tmp_path):
    from phosphor_photo.core import lut as L

    (tmp_path / "a/b").mkdir(parents=True)
    (tmp_path / ".hidden").mkdir()
    for p in ("one.cube", "a/two.CUBE", "a/b/three.cube", ".hidden/no.cube", "a/readme.txt"):
        (tmp_path / p).write_text("x")
    found, trunc = L.find_cubes(tmp_path)
    assert sorted(p.name for p in found) == ["one.cube", "three.cube", "two.CUBE"] and not trunc
    found, trunc = L.find_cubes(tmp_path, max_files=2)
    assert len(found) == 2 and trunc
    found, _ = L.find_cubes(tmp_path, max_depth=1)
    assert "three.cube" not in [p.name for p in found]
