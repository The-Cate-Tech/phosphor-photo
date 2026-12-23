# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Takes the store pictures from the real window, with the photos make-demo-photos.py draws.
    PYTHONPATH=src QT_QPA_PLATFORM=offscreen python3 scripts/screenshots.py PHOTO_FOLDER OUT_FOLDER"""

import os
import sys
import tempfile
import time

os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()

from PySide6.QtWidgets import QApplication  # noqa: E402

from phosphor_photo.ui import theme  # noqa: E402
from phosphor_photo.ui.main_window import MainWindow  # noqa: E402

app = QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(theme.stylesheet())


def settle(w):
    end = time.time() + 60
    quiet = 0
    while time.time() < end and quiet < 60:
        app.processEvents()
        time.sleep(0.01)
        quiet = quiet + 1 if w.full is not None and w._last_preview is not None and not w.render_preview._busy else 0


def window(photo, **values):
    w = MainWindow()
    w.resize(1480, 925)
    w.show()
    w.open_path(os.path.join(sys.argv[1], photo))
    settle(w)
    w._mutate(lambda s: [setattr(s, k, v) for k, v in values.items()])
    settle(w)
    return w


def shoot(w, name):
    w.lbl_time.setText("")
    w.statusBar().clearMessage()
    w.grab().save(os.path.join(sys.argv[2], name))
    w.close()
    app.processEvents()


shoot(window("lake-dawn.jpg", contrast=10, shadows=30, vibrance=22, temperature=6), "main.png")
w = window("lake-morning.jpg", angle=-2.6, shadows=25, vibrance=15)
i = w.panel.ratio_combo.findData("2.39")
w.panel.ratio_combo.setCurrentIndex(i)
w.panel.ratio_combo.activated.emit(i)
settle(w)
shoot(w, "crop.png")
