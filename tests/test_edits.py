# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
import json

from phosphor_photo.core.edits import EditState, apply_look, load_sidecar, save_sidecar, sidecar_path


def test_default_is_default():
    assert EditState().is_default()
    assert EditState().changed_fields() == []


def test_roundtrip_through_dict():
    s = EditState(exposure=1.25, contrast=-20, lut="x.cube", rotate=3, flip_h=True)
    s.lift = [0.2, -0.1, 5.0]
    s.hsl_sat[3] = 40.0
    s.curve = [[0, 0], [0.3, 0.2], [1, 1]]
    assert EditState.from_dict(s.to_dict()) == s


def test_from_dict_survives_garbage():
    s = EditState.from_dict(
        {"exposure": "abc", "lift": [1, 2], "curve": "nope", "rotate": 7, "bogus": 1, "hsl_hue": [1] * 8}
    )
    assert s.exposure == 0.0  # bad number -> default
    assert s.lift == [0.0, 0.0, 0.0]  # wrong length -> default
    assert s.curve == [[0.0, 0.0], [1.0, 1.0]]
    assert s.rotate == 3  # wrapped, not rejected
    assert s.hsl_hue == [1.0] * 8  # the valid one still loads


def test_sidecar_save_load_and_cleanup(tmp_path):
    photo = tmp_path / "IMG_0001.RW2"
    photo.write_bytes(b"not really a raw")
    assert save_sidecar(photo, EditState()) is None  # nothing to save
    assert not sidecar_path(photo).exists()

    s = EditState(exposure=0.7)
    path = save_sidecar(photo, s)
    assert path == tmp_path / "IMG_0001.RW2.phph"
    assert json.loads(path.read_text())["edits"]["exposure"] == 0.7
    assert load_sidecar(photo) == s
    assert not list(tmp_path.glob("*.tmp"))

    save_sidecar(photo, EditState())  # back to default removes it
    assert not path.exists()


def test_load_sidecar_missing_or_corrupt(tmp_path):
    photo = tmp_path / "a.jpg"
    assert load_sidecar(photo).is_default()
    sidecar_path(photo).write_text("{ not json")
    assert load_sidecar(photo).is_default()


def test_apply_look_copies_edits_not_geometry():
    src = EditState(exposure=1.0, saturation=30, rotate=1)
    src.gain = [0.3, 0.1, 2.0]
    dst = EditState(rotate=2, exposure=-1)
    out = apply_look(dst, src)
    assert out.exposure == 1.0 and out.saturation == 30 and out.gain == [0.3, 0.1, 2.0]
    assert out.rotate == 2  # geometry stays with the photo
    out.gain[0] = 9
    assert src.gain[0] == 0.3  # a copy, not an alias
