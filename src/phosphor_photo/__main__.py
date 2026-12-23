# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Entry point: `phosphor-photo [photo-or-folder]` or `python -m phosphor_photo`."""

from __future__ import annotations

import os
import sys


def _codecs() -> str:
    """Export a small picture in every format and open it again. Returns what went wrong."""
    import tempfile

    import numpy as np

    from .core import loader
    from .core.edits import EditState
    from .core.export import FORMATS, ExportOptions, export_image

    img = np.zeros((48, 64, 3), np.float32)
    img[..., 0], img[..., 1] = 0.8, 0.2
    with tempfile.TemporaryDirectory() as d:
        for name, (suffix, *_rest) in FORMATS.items():
            dest = os.path.join(d, "check" + suffix)
            export_image(img, EditState(), dest, ExportOptions(fmt=name, metadata="none"))
            if np.abs(loader.load_image(dest).linear - img).max() > 0.03:
                return f"{name} EXPORT IS WRONG"
    return ""


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    if "--version" in argv[1:]:
        from . import APP_NAME, __version__

        print(f"{APP_NAME} {__version__}")
        return 0
    # Bundled Qt would otherwise pick up a different Qt's plugin folder from the environment.
    os.environ.pop("QT_PLUGIN_PATH", None)

    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QApplication

    from . import APP_NAME
    from .ui import theme
    from .ui.main_window import MainWindow, app_icon

    QGuiApplication.setDesktopFileName("io.github.the_cate_tech.PhosphorPhoto")
    app = QApplication.instance() or QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("Cate-Tech")
    app.setWindowIcon(app_icon())
    app.setStyle("Fusion")
    app.setStyleSheet(theme.stylesheet())

    win = MainWindow()
    if "--check" in argv[1:]:
        # Self-test for packaging: the window builds, the icon loaded, the RAW decoder imports,
        # and pictures survive being exported and opened again.
        import rawpy  # noqa: F401

        from . import __version__

        ok = not app_icon().isNull() and not win.windowIcon().isNull()
        problem = _codecs() if ok else "ICON MISSING"
        print(f"{APP_NAME} {__version__}: {problem or 'ok'}")
        return 1 if problem else 0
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
