# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
import re

import pytest

pytest.importorskip("PySide6")


def test_every_icon_name_in_the_source_exists_and_draws():
    from PySide6.QtWidgets import QApplication

    from phosphor_photo.ui import icons

    app = QApplication.instance() or QApplication([])
    assert app
    src = icons.FOLDER.parent.parent  # the package under test, installed or not
    names = set()
    for f in src.rglob("*.py"):
        names |= set(re.findall(r'"(ph\.[a-z0-9-]+)"', f.read_text()))
    assert names, "expected to find icon names"
    for n in sorted(names):
        img = icons.icon(n).pixmap(24, 24).toImage()
        assert any(img.pixelColor(x, y).alpha() for x in range(24) for y in range(24)), n
    assert (icons.FOLDER / "LICENSE").is_file()
    assert icons.icon("ph.no-such-icon").isNull()
