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
    assert pump(app, lambda: not w.render_preview._busy)  # the full-size preview has replaced the first one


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


def pick_lens(p, key):
    i = p.lens_combo.findData(key)
    assert i >= 0, key
    p.lens_combo.setCurrentIndex(i)
    p.lens_combo.activated.emit(i)


def test_picking_a_lens_is_one_undo_step_and_sliding_keeps_its_name(app, win):
    from phosphor_photo.core import lenses

    open_ready(app, win)
    p = win.panel
    n = len(win.undo_stack)
    pick_lens(p, "lens:Sirui Saturn / Venus 35 mm")
    assert (win.state.squeeze, win.state.ana_format) == (1.575, "ff")
    assert len(win.undo_stack) == n + 1
    p._rows["squeeze"].nudge(-1)
    assert win.state.squeeze == pytest.approx(1.57) and p.squeeze_spin.value() == pytest.approx(1.57)
    assert win.state.lens == "Sirui Saturn / Venus 35 mm" and "Adjusted" in p.lens_note.text()
    pick_lens(p, "lens:Sirui S35 1.33× (24 / 35 / 50 / 75)")
    assert win.state.ana_format == "s35_crop"
    p.save_lens_as("My 50")
    assert [x.name for x in lenses.my_lenses()] == ["My 50"] and p.lens_combo.currentData() == "lens:My 50"
    p._forget_lens()
    assert lenses.my_lenses() == [] and win.state.squeeze == 1.33 and win.state.lens == ""
    pick_lens(p, "off")
    assert win.state.squeeze == 1.0 and win.state.ana_format == "ff"


@pytest.mark.parametrize("rotate", [0, 1])
def test_dragging_a_ring_measures_the_squeeze(app, win, rotate):
    from PySide6.QtCore import QPointF
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt

    open_ready(app, win)
    win._mutate(lambda s: setattr(s, "rotate", rotate))
    assert pump(app, lambda: win._last_preview.shape[0] > win._last_preview.shape[1]) if rotate else True
    pump(app, timeout=0.3)
    v = win.view
    # a circle seen through a 1.6x lens is an ellipse 1.6 times longer across the squeeze
    w, h = win._logical_size()
    long, short = min(w, h) * 0.8, min(w, h) * 0.5
    ew, eh = (long, short) if rotate else (short, long)
    win.panel.measure_btn.click()
    assert v.is_measuring()
    a, b = (v.mapFromScene(QPointF(x, y)) for x, y in ((4, 4), (4 + ew, 4 + eh)))
    QTest.mousePress(v.viewport(), Qt.MouseButton.LeftButton, pos=a)
    QTest.mouseMove(v.viewport(), b)
    QTest.mouseRelease(v.viewport(), Qt.MouseButton.LeftButton, pos=b)
    assert not v.is_measuring()
    assert win.state.squeeze == pytest.approx(1.6, abs=0.03)
    win.panel.measure_btn.click()
    QTest.keyClick(v, Qt.Key.Key_Escape)
    assert not v.is_measuring() and win.state.squeeze == pytest.approx(1.6, abs=0.03)


def test_anamorphic_controls_change_the_picture_and_apply_to_selected(app, win):
    from phosphor_photo.core.edits import load_sidecar

    open_ready(app, win)
    w0, h0 = win._logical_size()
    p = win.panel
    pick_lens(p, "x:2")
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
    assert win.state.squeeze == 1.42 and p.lens_combo.currentData() == "custom"
    win.undo()
    assert win.state.squeeze == 2.0
    # the other photo gets the lens setting, not the grade
    win.state.exposure = 1.0
    win.filmstrip.item(1).setSelected(True)
    win.apply_lens_to_selected()
    other = load_sidecar(win._folder / "b.dng")
    assert (other.squeeze, other.ana_format, other.exposure) == (2.0, "s35_crop", 0.0)


def test_quick_edits_never_leave_the_picture_stale(app, win):
    """Regression: a burst of edits could lose the last render and freeze the picture."""
    open_ready(app, win)
    for burst in range(25):
        for i in range(6):
            win._on_edited("squeeze", 1.2 + 0.02 * i + 0.01 * (burst % 5))
            if i % 2:
                app.processEvents()
        want = win._logical_size()[0] / win._logical_size()[1]
        assert pump(app, lambda: abs(win._last_preview.shape[1] / win._last_preview.shape[0] - want) < 0.03, timeout=5), burst


def test_picture_follows_a_drag_instead_of_waiting_for_it_to_stop(app, win, monkeypatch):
    from phosphor_photo.core import pipeline

    open_ready(app, win)
    pump(app, timeout=0.3)
    real, shown = pipeline.render, []
    monkeypatch.setattr(pipeline, "render", lambda *a, **k: (time.sleep(0.06), real(*a, **k))[1])
    win.render_preview.result.connect(lambda *_: shown.append(1))
    for i in range(40):  # events arrive faster than renders finish
        win._on_edited("exposure", i * 0.02)
        pump(app, timeout=0.02)
    assert len(shown) >= 5


def test_result_from_the_previous_photo_is_dropped(app, win):
    open_ready(app, win)
    pump(app, timeout=0.3)
    shown = []
    win.render_preview.result.connect(lambda *_: shown.append(1))
    win.request_render()
    win.render_preview.cancel()
    pump(app, timeout=0.6)
    assert not shown


def test_drag_uses_a_small_preview_and_release_brings_the_sharp_one(app, win):
    open_ready(app, win)
    win._set_preview_edge(64)
    assert pump(app, lambda: max(win._last_preview.shape[:2]) == 64)
    win._begin_gesture()
    win._on_edited("exposure", 0.5)
    assert pump(app, lambda: max(win._last_preview.shape[:2]) == 32)
    win._end_gesture()
    assert pump(app, lambda: max(win._last_preview.shape[:2]) == 64)


def drag(view, a, b, steps=5):
    """Drag with the left button between two scene points."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtTest import QTest

    vp = view.viewport()
    pa, pb = view.mapFromScene(QPointF(*a)), view.mapFromScene(QPointF(*b))
    QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pa)
    for i in range(1, steps + 1):
        QTest.mouseMove(vp, pa + (pb - pa) * i / steps)
    QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pb)


def settled(app, w):
    return pump(app, lambda: not w.render_preview._busy and not w.render_full._busy) and pump(app, timeout=0.1)


def test_cropping_with_the_mouse(app, win):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    open_ready(app, win)
    W, H = win.view._logical
    win.a_crop.trigger()
    settled(app, win)
    assert win.crop_mode and win.panel.crop_btn.isChecked() and win.view.is_cropping()
    settled(app, win)
    drag(win.view, (W, H), (W * 0.6, H * 0.5))
    x, y, w, h = win.state.crop
    assert (x, y) == (0, 0) and w == pytest.approx(0.6, abs=0.03) and h == pytest.approx(0.5, abs=0.03)
    assert win.view._logical == (W, H)  # still showing the whole picture
    drag(win.view, (W * 0.3, H * 0.25), (W * 0.4, H * 0.35))
    assert win.state.crop[0] == pytest.approx(0.1, abs=0.03)
    QTest.keyClick(win.view, Qt.Key.Key_Return)
    assert not win.crop_mode and not win.panel.crop_btn.isChecked()
    settled(app, win)
    assert win.view._logical[0] == pytest.approx(W * w, abs=2)
    win.undo()  # the move
    win.undo()  # the resize
    assert win.state.crop == [0, 0, 1, 1]
    settled(app, win)
    assert win.view._logical == (W, H)


def test_escape_puts_the_crop_back_and_ratio_locks_the_shape(app, win):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    open_ready(app, win)
    W, H = win.view._logical
    i = win.panel.ratio_combo.findData("2.39")
    win.panel.ratio_combo.setCurrentIndex(i)
    win.panel.ratio_combo.activated.emit(i)
    assert win.crop_mode and win.state.crop_ratio == "2.39"
    x, y, w, h = win._crop_frame()
    assert w / h == pytest.approx(2.39, rel=0.01)
    win.panel.cropTurn.emit()
    x, y, w, h = win._crop_frame()
    assert h / w == pytest.approx(2.39, rel=0.01)
    settled(app, win)
    drag(win.view, (x + w, y + h), (x + w * 0.7, y + h * 0.7))
    x, y, w, h = win._crop_frame()
    assert h / w == pytest.approx(2.39, rel=0.01)
    QTest.keyClick(win.view, Qt.Key.Key_Escape)
    assert not win.crop_mode and win.state.crop == [0, 0, 1, 1] and win.state.crop_ratio == "free"


def test_drawing_a_line_straightens(app, win):
    open_ready(app, win)
    W, H = win.view._logical
    win.start_level_line()
    drag(win.view, (W * 0.1, H * 0.5), (W * 0.9, H * 0.5 + W * 0.8 * 0.1))
    assert win.state.angle == pytest.approx(-5.71, abs=0.4)
    assert not win.view.is_measuring()
    settled(app, win)
    assert win.view._logical[0] < W


def test_rotate_right_is_right_even_when_mirrored(app, win):
    from phosphor_photo.core import pipeline

    open_ready(app, win)
    win.a_fliph.trigger()
    before = pipeline.apply_geometry(win.half.linear, win.state)
    win.a_right.trigger()
    after = pipeline.apply_geometry(win.half.linear, win.state)
    import numpy as np

    assert np.allclose(after, np.rot90(before, -1), atol=1e-4)


def test_changing_photo_while_cropping(app, win):
    open_ready(app, win)
    win.set_crop_mode(True)
    open_ready(app, win, "b.dng")
    assert not win.crop_mode and not win.view.is_cropping() and not win.panel.crop_btn.isChecked()


def test_batch_export_uses_each_photos_edits_and_reports_bad_files(app, win, tmp_path, monkeypatch):
    import numpy as np
    from PIL import Image

    from phosphor_photo.core.edits import EditState, save_sidecar
    from phosphor_photo.core.export import ExportOptions
    from phosphor_photo.ui import main_window

    st = EditState()
    st.crop = [0, 0, 0.5, 0.5]
    save_sidecar(str(win._folder / "b.dng"), st)
    (win._folder / "c.dng").write_bytes(b"not a photo")
    warned = []
    monkeypatch.setattr(main_window.QMessageBox, "warning", lambda *a: warned.append(a[2]))
    open_ready(app, win)
    win._mutate(lambda s: setattr(s, "exposure", 1.0))
    out = tmp_path / "out"
    photos = [str(win._folder / n) for n in ("a.dng", "b.dng", "c.dng")]
    win.run_batch(photos, str(out), ExportOptions(quality=95))
    assert pump(app, lambda: win._batch is None, 60)
    assert sorted(p.name for p in out.iterdir()) == ["a-edit.jpg", "b-edit.jpg"]
    a, b = (np.asarray(Image.open(out / f"{n}-edit.jpg")).astype(float) for n in "ab")
    assert abs(a.shape[1] - 2 * b.shape[1]) <= 2
    assert a[: b.shape[0], : b.shape[1]].mean() > b.mean() + 5
    assert len(warned) == 1 and "c.dng" in warned[0]
    win.run_batch(photos[:1], str(out), ExportOptions())
    assert pump(app, lambda: win._batch is None, 60)
    assert (out / "a-edit-2.jpg").exists()


def test_export_dialog_for_many(app, win, tmp_path):
    from phosphor_photo.ui.dialogs import ExportDialog

    d = ExportDialog(win, str(tmp_path / "exports"), count=3)
    d.fmt.setCurrentIndex(1)
    assert d.destination() == str(tmp_path / "exports")  # no file suffix on a folder
    assert d.options().metadata in ("no_gps", "none")
