# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Entry point: `phosphor-photo [photo-or-folder]` or `python -m phosphor_photo`."""

from __future__ import annotations

import os
import sys


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    # Bundled Qt would otherwise pick up a different Qt's plugin folder from the environment.
    os.environ.pop("QT_PLUGIN_PATH", None)

    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QApplication

    from . import APP_NAME
    from .ui import theme
    from .ui.main_window import MainWindow, app_icon

    QGuiApplication.setDesktopFileName("phosphor-photo")
    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("Cate-Tech")
    app.setWindowIcon(app_icon())
    app.setStyle("Fusion")
    app.setStyleSheet(theme.stylesheet())

    win = MainWindow()
    win.show()
    for arg in argv[1:]:
        if os.path.isdir(arg):
            files = win._list_folder(arg)
            if files:
                win.open_path(files[0])
                break
        elif os.path.isfile(arg):
            win.open_path(arg)
            break
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
