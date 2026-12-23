# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Icons from the Phosphor Icons set (MIT, see assets/icons/LICENSE), drawn from the few SVG
files we ship. Names keep the set's usual "ph." prefix.

A wrong icon name must never stop the program from starting, so a bad name gives an
empty icon. The test-suite checks every name used in the source, so it can't ship.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from . import theme

FOLDER = Path(__file__).resolve().parent.parent / "assets" / "icons"
_SIZES = (16, 20, 24, 32, 40, 48)


def _pixmap(svg: str, color: str, size: int) -> QPixmap:
    r = QSvgRenderer(QByteArray(svg.replace("currentColor", color).encode()))
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    r.render(p)
    p.end()
    return pm


@lru_cache(maxsize=256)
def icon(name: str, color: str | None = None, active: str | None = None, disabled: str | None = None) -> QIcon:
    out = QIcon()
    try:
        svg = (FOLDER / f"{name.removeprefix('ph.')}.svg").read_text(encoding="utf-8")
    except OSError:
        return out
    for mode, c in (
        (QIcon.Mode.Normal, color or theme.LABEL),
        (QIcon.Mode.Active, active or theme.HOVER_FG),
        (QIcon.Mode.Disabled, disabled or theme.DISABLED),
    ):
        for size in _SIZES:
            out.addPixmap(_pixmap(svg, c, size), mode)
    return out
