# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Icons from the Phosphor Icons set (MIT), through qtawesome's "ph." prefix.

A wrong icon name must never stop the program from starting, so a bad name gives an
empty icon. The test-suite checks every name used in the source, so it can't ship.
"""

from __future__ import annotations

import qtawesome as qta
from PySide6.QtGui import QIcon

from . import theme


def icon(name: str, color: str | None = None, active: str | None = None, disabled: str | None = None) -> QIcon:
    try:
        return qta.icon(
            name,
            color=color or theme.LABEL,
            color_active=active or theme.HOVER_FG,
            color_disabled=disabled or theme.DISABLED,
        )
    except Exception:
        return QIcon()
