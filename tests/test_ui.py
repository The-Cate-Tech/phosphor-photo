# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Drives the real window headless (Qt's offscreen platform) with the synthetic DNG."""

import os
import shutil
import time
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

DNG = Path(__file__).parent / "data" / "synthetic.dng"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def pump(app, cond=None, timeout=20.0):
    t = time.time()
    while time.time() - t < timeout:
        app.processEvents()
        if cond is not None and cond():
            return True
        time.sleep(0.01)
    return cond is None


@pytest.fixture
def win(app, tmp_path):
    QSettings("Cate-Tech", "phosphor-photo").clear()  # the config folder is a throwaway (see conftest)
    from phosphor_photo.ui import theme
    from phosphor_photo.ui.main_window import MainWindow

    app.setStyleSheet(theme.stylesheet())
    folder = tmp_path / "shoot"
    folder.mkdir()
    shutil.copy(DNG, folder / "a.dng")
    shutil.copy(DNG, folder / "b.dng")
    w = MainWindow()
    w.show()
    w._folder = folder
    yield w
    w.close()
    pump(app, timeout=0.2)


def open_ready(app, w, name="a.dng"):
    w.open_path(str(w._folder / name))
    assert pump(app, lambda: w.full is not None and w._last_preview is not None)


def test_open_shows_picture_and_filmstrip(app, win):
    open_ready(app, win)
    assert win.view.has_image()
    assert win.filmstrip.count() == 2
    assert "a.dng" in win.windowTitle()
    assert win.half is not None and win.half.raw


def test_slider_edit_changes_picture_and_is_one_undo_step(app, win):
    open_ready(app, win)
    before = win._last_preview.copy()
    row = win.panel._rows["exposure"]
    row.pressed.emit()
    for v in (0.5, 1.0, 1.5):  # a drag: three moves, one gesture
        row.set_value(v, emit=True)
    row.released.emit()
    assert pump(app, lambda: not (win._last_preview == before).all())
    assert win.state.exposure == 1.5 and len(win.undo_stack) == 1
    win.undo()
    assert win.state.exposure == 0.0 and win.panel._rows["exposure"].value() == 0.0
    win.redo()
    assert win.state.exposure == 1.5


def test_sidecar_written_and_restored(app, win):
    from phosphor_photo.core.edits import sidecar_path

    open_ready(app, win)
    win.panel._rows["contrast"].set_value(30, emit=True)
    win._flush_save()
    assert sidecar_path(win._folder / "a.dng").exists()
    win.open_path(str(win._folder / "b.dng"))
    pump(app, lambda: win.path.endswith("b.dng") and win.full is not None)
    assert win.state.is_default()
    open_ready(app, win, "a.dng")
    assert win.state.contrast == 30
    assert win.panel._rows["contrast"].value() == 30


def test_before_after_clip_and_geometry(app, win):
    open_ready(app, win)
    win.a_before.setChecked(True)
    assert win.show_original
    win.panel._rows["exposure"].set_value(2.0, emit=True)  # editing leaves before/after mode
    assert not win.show_original
    win.a_clip.setChecked(True)
    pump(app, timeout=0.5)
    win.a_right.trigger()
    assert win.state.rotate == 1 and win._logical_size()[0] < win._logical_size()[1]


def test_reset_group_and_reset_all(app, win):
    open_ready(app, win)
    win.panel._rows["saturation"].set_value(40, emit=True)
    win.panel._rows["vibrance"].set_value(40, emit=True)
    win.panel.resetGroup.emit(["saturation", "vibrance"])
    assert win.state.saturation == 0 and win.state.vibrance == 0
    win.panel._rows["tint"].set_value(10, emit=True)
    win.reset_all()
    assert win.state.is_default()


def test_wheels_curve_and_lut_controls(app, win, tmp_path):
    from phosphor_photo.core import lut as L

    open_ready(app, win)
    win.panel.wheels["gain"].changed.emit([0.4, 0.2, 10.0])
    assert win.state.gain == [0.4, 0.2, 10.0]
    win.panel.curve.changed.emit([[0, 0], [0.5, 0.4], [1, 1]])
    assert win.state.curve == [[0, 0], [0.5, 0.4], [1, 1]]
    L.write_cube(L.identity_lut(5), tmp_path / "id.cube")
    name = L.import_lut(tmp_path / "id.cube")
    win.panel.refresh_luts(select=name)
    win.panel._lut_picked(0)
    assert win.state.lut == "id.cube"
    win.panel._emit_band("hsl_sat", 2, 25.0)
    assert win.state.hsl_sat[2] == 25.0 and win.state.hsl_sat[0] == 0.0


def test_paste_look_writes_sidecars_for_other_selected_photos(app, win):
    from phosphor_photo.core.edits import load_sidecar

    open_ready(app, win)
    win.panel._rows["contrast"].set_value(44, emit=True)
    win.copy_look()
    win.filmstrip.item(1).setSelected(True)
    win.paste_look()
    assert load_sidecar(win._folder / "b.dng").contrast == 44


def test_zoom_100_requests_a_full_resolution_render(app, win):
    open_ready(app, win)
    win._set_preview_edge(32)  # the test picture is tiny: force a preview smaller than the photo
    assert pump(app, lambda: win._last_preview is not None and max(win._last_preview.shape[:2]) == 32)
    win.view.one_to_one()
    win._settle.stop()
    win._render_full_if_needed()
    assert pump(app, lambda: win._showing_full)
    assert win._last_preview.shape[1] == 32 and not win.view.is_fit()


def test_export_through_the_dialog_task(app, win, tmp_path):
    from PIL import Image

    from phosphor_photo.core.export import ExportOptions
    from phosphor_photo.ui.tasks import ExportTask

    open_ready(app, win)
    out = tmp_path / "out.jpg"
    done = []
    t = ExportTask(win.path, win.full.linear, win.full.baseline_ev, win.state, str(out), ExportOptions())
    t.signals.done.connect(done.append)
    win._track(t)
    from PySide6.QtCore import QThreadPool

    QThreadPool.globalInstance().start(t)
    assert pump(app, lambda: done)
    assert Image.open(out).size == (96, 64)


def test_unreadable_file_does_not_crash(app, win, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: None)
    bad = win._folder / "broken.rw2"
    bad.write_bytes(b"nope" * 100)
    win.open_path(str(bad))
    assert pump(app, lambda: "⚠" in win.lbl_info.text())


def test_nudge_buttons_step_the_slider_as_one_undo_step(app, win):
    row = win.panel._rows["exposure"]
    before = win.state.exposure
    row.nudge(+1)
    assert win.state.exposure > before
    row.nudge(+1, 10)
    assert abs(win.state.exposure - before) > 0.2
    n = len(win.undo_stack)
    row.nudge(-1)
    assert len(win.undo_stack) == n + 1


def test_lut_browser_scans_filters_and_imports(app, win, tmp_path):
    from PySide6.QtTest import QTest

    from phosphor_photo.core import lut as L
    from phosphor_photo.ui.dialogs import LutBrowser

    (tmp_path / "sub").mkdir()
    L.write_cube(L.identity_lut(5), tmp_path / "warm.cube")
    L.write_cube(L.identity_lut(5), tmp_path / "sub" / "cold.cube")
    (tmp_path / "sub" / "broken.cube").write_text("not a lut")
    dlg = LutBrowser()
    dlg.folder.setCurrentText(str(tmp_path))
    dlg.scan()
    for _ in range(50):
        QTest.qWait(40)
        if dlg.list.count():
            break
    assert dlg.list.count() == 3
    dlg.filter.setText("cold")
    assert dlg.list.count() == 1
    dlg.filter.setText("")
    dlg.list.selectAll()
    dlg.import_selected()
    assert sorted(dlg.imported) == ["cold.cube", "warm.cube"]  # the broken one was refused
    assert "Couldn't add" in dlg.info.text()


def test_check_flag_builds_window_and_finds_the_icon(app, capsys):
    from phosphor_photo.__main__ import main

    assert main(["phosphor-photo", "--check"]) == 0
    assert "ok" in capsys.readouterr().out
    assert main(["phosphor-photo", "--version"]) == 0
    from phosphor_photo import __version__

    assert __version__ in capsys.readouterr().out


def test_anamorphic_controls_change_the_picture_and_apply_to_selected(app, win):
    from phosphor_photo.core.edits import load_sidecar

    open_ready(app, win)
    w0, h0 = win._logical_size()
    p = win.panel
    p.squeeze_combo.setCurrentIndex(p.squeeze_combo.findData(2.0))
    assert win.state.squeeze == 2.0
    w1, h1 = win._logical_size()
    assert h1 == h0 and abs(w1 - 2 * w0) <= 1
    p.format_combo.setCurrentIndex(p.format_combo.findData("s35_crop"))
    assert win.state.ana_format == "s35_crop"
    assert pump(app, lambda: win._last_preview is not None and win._last_preview.shape[1] > win._last_preview.shape[0])
    p.axis_combo.setCurrentIndex(p.axis_combo.findData("vertical"))
    assert win.state.ana_axis == "vertical" and win._logical_size()[1] > win._logical_size()[0]
    win.undo()
    assert win.state.ana_axis == "auto" and p.axis_combo.currentData() == "auto"
    p.squeeze_spin.setValue(1.42)  # custom value
    assert win.state.squeeze == 1.42 and p.squeeze_combo.currentData() == -1.0
    win.undo()
    assert win.state.squeeze == 2.0
    # the other photo gets the lens setting, not the grade
    win.state.exposure = 1.0
    win.filmstrip.item(1).setSelected(True)
    win.apply_lens_to_selected()
    other = load_sidecar(win._folder / "b.dng")
    assert (other.squeeze, other.ana_format, other.exposure) == (2.0, "s35_crop", 0.0)
