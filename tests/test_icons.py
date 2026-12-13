# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")


def test_every_icon_name_in_the_source_exists():
    import qtawesome as qta
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    src = Path(__file__).resolve().parent.parent / "src"
    names = set()
    for f in src.rglob("*.py"):
        names |= set(re.findall(r'"(ph\.[a-z0-9-]+)"', f.read_text()))
    assert names, "expected to find icon names"
    bad = []
    for n in sorted(names):
        try:
            qta.icon(n)
        except Exception:
            bad.append(n)
    assert not bad, f"unknown Phosphor icon names: {bad}"
