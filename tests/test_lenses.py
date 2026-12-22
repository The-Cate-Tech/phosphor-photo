# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
import pytest

from phosphor_photo.core import lenses as L
from phosphor_photo.core.edits import ANA_FORMATS, SQUEEZE_MAX, EditState


def test_built_in_list_is_sane():
    names = [x.name for x in L.BUILT_IN]
    assert len(set(names)) == len(names)
    for x in L.BUILT_IN:
        assert 1.0 < x.squeeze <= SQUEEZE_MAX and x.ana_format in ANA_FORMATS and x.note


@pytest.mark.parametrize("true", [1.25, 1.33, 1.575, 1.8])
@pytest.mark.parametrize("applied", [1.0, 1.33, 1.6])
def test_measuring_finds_the_true_squeeze_whatever_is_applied(true, applied):
    # a circle 100 across is recorded 100/true wide, then stretched by what's applied
    assert L.measured_squeeze(100 / true * applied, 100, applied, vertical=False) == pytest.approx(true, abs=1e-3)
    assert L.measured_squeeze(100, 100 / true * applied, applied, vertical=True) == pytest.approx(true, abs=1e-3)


def test_save_update_find_forget():
    L.save_lens("Weird one", 1.4237, "s35_crop")
    L.save_lens("Weird one", 1.41, "ff")
    assert [(x.name, x.squeeze, x.ana_format) for x in L.my_lenses()] == [("Weird one", 1.41, "ff")]
    assert L.find("Weird one").squeeze == 1.41
    L.forget_lens("Weird one")
    assert L.my_lenses() == [] and L.find("Weird one") is None
    for bad in ("  ", L.BUILT_IN[0].name):
        with pytest.raises(ValueError):
            L.save_lens(bad, 1.5, "ff")


def test_damaged_lens_file_never_stops_the_app():
    f = L._file()
    f.parent.mkdir(parents=True, exist_ok=True)
    for text in ("not json", "[]", '{"lenses": 3}', '{"lenses": [1, {"name": "x"}, {"name": "y", "squeeze": "NaN"}]}'):
        f.write_text(text)
        assert L.my_lenses() == []
    f.write_text('{"lenses": [{"name": "ok", "squeeze": 1.5}, {"name": "huge", "squeeze": 99}]}')
    assert [x.name for x in L.my_lenses()] == ["ok"]


def test_lens_name_in_a_sidecar_is_only_a_label():
    assert EditState.from_dict({"lens": 5}).lens == "5"
    assert len(EditState.from_dict({"lens": "x" * 500}).lens) == 80
