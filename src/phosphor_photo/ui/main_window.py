# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The main window: filmstrip, picture, edit panel, and the glue between them."""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QSettings, QSize, Qt, QThreadPool, QTimer
from PySide6.QtGui import QAction, QActionGroup, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, __version__
from ..core import crop as cropmath
from ..core import lenses, loader, pipeline
from ..core.edits import ANGLE_MAX, CROP_FIELDS, LENS_FIELDS, SQUEEZE_MAX, EditState, apply_look, load_sidecar, save_sidecar, sidecar_path
from . import icons, theme
from .dialogs import ExportDialog
from .panels import EditPanel
from .tasks import BatchExportTask, ExportTask, LoadTask, RenderController, ThumbTask, to_qimage
from .view import ImageView

ASSETS = Path(__file__).resolve().parent.parent / "assets"
PREVIEW_EDGES = [("Fast · 1600 px", 1600), ("Balanced · 2560 px", 2560), ("Sharp · 3840 px", 3840)]


def untinted_icon(pm: QPixmap) -> QIcon:
    """Qt colours the selected icon blue. A photo's thumbnail has to keep its own colours."""
    icon = QIcon(pm)
    icon.addPixmap(pm, QIcon.Mode.Selected)
    return icon


def _natural_key(p: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", os.path.basename(p))]


def app_icon() -> QIcon:
    return QIcon(str(ASSETS / "phosphor-photo.svg"))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.setAcceptDrops(True)
        self.resize(1480, 920)
        self.settings = QSettings("Cate-Tech", "phosphor-photo")

        # ---- document state
        self.path: str | None = None
        self.half: loader.LoadedImage | None = None
        self.full: loader.LoadedImage | None = None
        self.state = EditState()
        self.undo_stack: list[EditState] = []
        self.redo_stack: list[EditState] = []
        self._gesture_base: EditState | None = None
        self._look: EditState | None = None
        self.folder_files: list[str] = []
        self._folder_token = 0
        self.show_original = False
        self.crop_mode = False
        self._crop_before: tuple | None = None  # what Esc goes back to
        self._batch: BatchExportTask | None = None
        self.clip_overlay = False
        try:
            edge = int(self.settings.value("preview_edge", 2560))
        except (TypeError, ValueError):
            edge = 2560
        self.preview_edge = edge if edge in dict(PREVIEW_EDGES).values() else 2560  # ignore a stale or hand-edited value
        self._preview_cache: tuple | None = None
        self._last_preview: np.ndarray | None = None
        self._showing_full = False
        self._t_request = 0.0
        self._save_warned = False

        # ---- workers
        self.render_preview = RenderController(self)
        self.render_preview.result.connect(self._on_preview)
        self.render_preview.failed.connect(self._on_render_failed)
        self.render_full = RenderController(self)
        self.render_full.result.connect(self._on_full_render)
        self.render_full.failed.connect(self._on_render_failed)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.thumb_pool = QThreadPool(self)
        self.thumb_pool.setMaxThreadCount(2)
        self._tasks: list = []  # keep runnables (and their signals) alive while they work

        self._settle = QTimer(self, singleShot=True, interval=450)
        self._settle.timeout.connect(self._render_full_if_needed)
        self._save_timer = QTimer(self, singleShot=True, interval=700)
        self._save_timer.timeout.connect(self._save_sidecar_now)

        self._build_ui()
        self._build_actions()
        self._update_actions()
        if (g := self.settings.value("geometry")) is not None:
            self.restoreGeometry(g)

    # ================================================================== UI
    def _build_ui(self) -> None:
        self.view = ImageView()
        self.view.zoomChanged.connect(self._on_zoom)
        self.view.doubleClicked.connect(self.view.toggle_fit_100)
        self.view.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        hint = QWidget()
        hl = QVBoxLayout(hint)
        hl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo = QLabel()
        logo.setPixmap(app_icon().pixmap(QSize(112, 112)))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("Drop a photo here")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(f"font-size:16px; color:{theme.HOVER_FG};")
        sub = QLabel("RW2 · DNG · JPEG   (and other RAW formats LibRaw knows, untested)")
        sub.setObjectName("dim")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn = QPushButton("Open a photo…")
        btn.setObjectName("primary")
        btn.setFixedWidth(160)
        btn.clicked.connect(self.open_dialog)
        for w in (logo, title, sub):
            hl.addWidget(w)
        hl.addSpacing(8)
        hl.addWidget(btn, 0, Qt.AlignmentFlag.AlignHCenter)

        self.stack = QStackedWidget()
        self.stack.addWidget(hint)
        self.stack.addWidget(self.view)

        self.filmstrip = QListWidget()
        self.filmstrip.setViewMode(QListWidget.ViewMode.IconMode)
        self.filmstrip.setFlow(QListWidget.Flow.LeftToRight)
        self.filmstrip.setWrapping(False)
        self.filmstrip.setMovement(QListWidget.Movement.Static)
        self.filmstrip.setIconSize(QSize(112, 76))
        self.filmstrip.setFixedHeight(128)
        self.filmstrip.setHorizontalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.filmstrip.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.filmstrip.setUniformItemSizes(True)
        self.filmstrip.currentItemChanged.connect(self._filmstrip_changed)

        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(0)
        ll.addWidget(self.stack, 1)
        ll.addWidget(self.filmstrip)

        self.panel = EditPanel()
        self.panel.edited.connect(self._on_edited)
        self.panel.begin.connect(self._begin_gesture)
        self.panel.end.connect(self._end_gesture)
        self.panel.resetGroup.connect(self._reset_group)
        self.panel.autoExposure.connect(self._auto_exposure)
        self.panel.status.connect(lambda m: self.statusBar().showMessage(m, 6000))
        self.panel.applyLens.connect(self.apply_lens_to_selected)
        self.panel.measureLens.connect(self.start_lens_measure)
        self.panel.cropMode.connect(self.set_crop_mode)
        self.panel.cropRatio.connect(self._crop_ratio)
        self.panel.cropTurn.connect(self._crop_turn)
        self.panel.levelLine.connect(self.start_level_line)
        self.view.lineDrawn.connect(self._line_drawn)
        self.view.cropBegin.connect(self._begin_gesture)
        self.view.cropChanged.connect(self._crop_dragged)
        self.view.cropEnd.connect(self._end_gesture)
        self.view.cropAccepted.connect(lambda: self.set_crop_mode(False))
        self.view.cropCancelled.connect(self._crop_cancel)
        self.view.measured.connect(self._lens_measured)
        self.view.measureCancelled.connect(lambda: self.statusBar().showMessage("Measuring cancelled.", 3000))

        central = QWidget()
        cl = QVBoxLayout(central)
        cl.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.setSpacing(0)
        row.addWidget(left, 1)
        row.addWidget(self.panel)
        cl.addLayout(row)
        self.setCentralWidget(central)

        self.lbl_info = QLabel("")
        self.lbl_zoom = QLabel("")
        self.lbl_time = QLabel("")
        sb = self.statusBar()
        sb.addWidget(self.lbl_info, 1)
        credit = QLabel(f"{APP_NAME} {__version__} · By Dennis Godowsky, a.k.a. Cate-Tech")
        credit.setObjectName("credit")
        credit.setStyleSheet(f"color: {theme.LABEL}; font-size: 10px; padding-right: 12px;")
        sb.addPermanentWidget(credit)
        sb.addPermanentWidget(self.lbl_time)
        sb.addPermanentWidget(self.lbl_zoom)

    def _act(self, text: str, icon: str | None, slot, shortcut: str | QKeySequence | None = None,
             checkable: bool = False, tip: str = "") -> QAction:  # fmt: skip
        a = QAction(text, self)
        if icon:
            a.setIcon(icons.icon(icon))
        if shortcut:
            a.setShortcut(shortcut if isinstance(shortcut, QKeySequence) else QKeySequence(shortcut))
        a.setCheckable(checkable)
        a.setToolTip(f"{text}  ({a.shortcut().toString()})" if shortcut else (tip or text))
        if checkable:
            a.toggled.connect(slot)
        else:
            a.triggered.connect(lambda _=False, s=slot: s())
        return a

    def _build_actions(self) -> None:
        A = self._act
        self.a_open = A("Open…", "ph.folder-open", self.open_dialog, QKeySequence.StandardKey.Open)
        self.a_folder = A("Open folder…", "ph.folders", self.open_folder_dialog, "Ctrl+Shift+O")
        self.a_export = A("Export…", "ph.export", self.export_dialog, "Ctrl+E")
        self.a_batch = A("Export selected photos…", "ph.images", self.export_selected, "Ctrl+Shift+E")
        self.a_crop = A("Crop", "ph.crop", lambda: self.set_crop_mode(not self.crop_mode), "C")
        self.a_undo = A("Undo", "ph.arrow-u-up-left", self.undo, QKeySequence.StandardKey.Undo)
        self.a_redo = A("Redo", "ph.arrow-u-up-right", self.redo, QKeySequence("Ctrl+Shift+Z"))
        self.a_reset = A("Reset all edits", "ph.arrow-counter-clockwise", self.reset_all, "Ctrl+Shift+R")
        self.a_copy = A("Copy look", "ph.copy", self.copy_look, "Ctrl+Shift+C")
        self.a_paste = A("Paste look", "ph.clipboard-text", self.paste_look, "Ctrl+Shift+V")
        self.a_save_look = A("Save look to file…", None, self.save_look_file)
        self.a_load_look = A("Apply look from file…", None, self.load_look_file)
        self.a_left = A("Rotate left", "ph.arrow-counter-clockwise", lambda: self._geom("rotate", -1), "Ctrl+[")
        self.a_right = A("Rotate right", "ph.arrow-clockwise", lambda: self._geom("rotate", 1), "Ctrl+]")
        self.a_fliph = A("Flip horizontal", "ph.arrows-left-right", lambda: self._geom("flip_h"))
        self.a_flipv = A("Flip vertical", "ph.arrows-down-up", lambda: self._geom("flip_v"))
        self.a_fit = A("Fit to window", "ph.arrows-in", lambda: self.view.fit(), "Ctrl+0")
        self.a_100 = A("100%", "ph.magnifying-glass-plus", lambda: self.view.one_to_one(), "Ctrl+1")
        self.a_before = A("Before / after", "ph.eye", self._toggle_original, "\\", checkable=True)
        self.a_clip = A("Show clipping", "ph.warning", self._toggle_clip, "J", checkable=True)
        self.a_about = A("About", None, self.about)

        tb = QToolBar("Main")
        tb.setMovable(False)
        tb.setIconSize(QSize(20, 20))
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        for a in (self.a_open, self.a_folder, self.a_export, self.a_batch):
            tb.addAction(a)
        tb.addSeparator()
        for a in (self.a_undo, self.a_redo, self.a_reset):
            tb.addAction(a)
        tb.addSeparator()
        for a in (self.a_copy, self.a_paste):
            tb.addAction(a)
        tb.addSeparator()
        for a in (self.a_crop, self.a_left, self.a_right, self.a_fliph, self.a_flipv):
            tb.addAction(a)
        tb.addSeparator()
        for a in (self.a_fit, self.a_100, self.a_before, self.a_clip):
            tb.addAction(a)
        self.addToolBar(tb)

        mb = self.menuBar()
        m = mb.addMenu("&File")
        for a in (self.a_open, self.a_folder):
            m.addAction(a)
        m.addSeparator()
        m.addAction(self.a_export)
        m.addAction(self.a_batch)
        m.addSeparator()
        quit_ = QAction("Quit", self)
        quit_.setShortcut(QKeySequence.StandardKey.Quit)
        quit_.triggered.connect(self.close)
        m.addAction(quit_)
        m = mb.addMenu("&Edit")
        for a in (self.a_undo, self.a_redo, self.a_reset):
            m.addAction(a)
        m.addSeparator()
        for a in (self.a_copy, self.a_paste, self.a_save_look, self.a_load_look):
            m.addAction(a)
        m.addSeparator()
        for a in (self.a_crop, self.a_left, self.a_right, self.a_fliph, self.a_flipv):
            m.addAction(a)
        m = mb.addMenu("&View")
        for a in (self.a_fit, self.a_100, self.a_before, self.a_clip):
            m.addAction(a)
        m.addSeparator()
        sub = m.addMenu("Preview quality")
        grp = QActionGroup(self)
        for label, edge in PREVIEW_EDGES:
            act = QAction(label, self, checkable=True)
            act.setChecked(edge == self.preview_edge)
            act.triggered.connect(lambda _=False, e=edge: self._set_preview_edge(e))
            grp.addAction(act)
            sub.addAction(act)
        m = mb.addMenu("&Help")
        m.addAction(self.a_about)

        # arrow keys step through the folder while the picture has focus (not while a slider does)
        for key, step in ((Qt.Key.Key_Right, 1), (Qt.Key.Key_Left, -1)):
            sc = QShortcut(QKeySequence(key), self.view)
            sc.setContext(Qt.ShortcutContext.WidgetShortcut)
            sc.activated.connect(lambda s=step: self._step(s))

    def _update_actions(self) -> None:
        has = self.path is not None
        for a in (self.a_export, self.a_batch, self.a_crop, self.a_reset, self.a_copy, self.a_left, self.a_right, self.a_fliph,
                  self.a_flipv, self.a_fit, self.a_100, self.a_before, self.a_clip, self.a_save_look):  # fmt: skip
            a.setEnabled(has)
        self.a_undo.setEnabled(bool(self.undo_stack))
        self.a_redo.setEnabled(bool(self.redo_stack))
        self.a_paste.setEnabled(has and self._look is not None)
        self.a_load_look.setEnabled(has)
        self.panel.setEnabled(has)

    # ================================================================== opening
    def open_dialog(self) -> None:
        exts = " ".join(f"*{e} *{e.upper()}" for e in sorted(loader.ALL_EXTENSIONS))
        start = self.settings.value("last_dir", str(Path.home()))
        path, _ = QFileDialog.getOpenFileName(self, "Open a photo", start, f"Photos ({exts});;All files (*)")
        if path:
            self.open_path(path)

    def open_folder_dialog(self) -> None:
        start = self.settings.value("last_dir", str(Path.home()))
        d = QFileDialog.getExistingDirectory(self, "Open a folder of photos", start)
        if d:
            files = self._list_folder(d)
            if not files:
                QMessageBox.information(self, APP_NAME, "No supported photos in that folder.")
                return
            self.open_path(files[0])

    @staticmethod
    def _list_folder(d: str) -> list[str]:
        try:
            names = [os.path.join(d, n) for n in os.listdir(d)]
        except OSError:
            return []
        return sorted((p for p in names if os.path.isfile(p) and loader.is_supported(p)), key=_natural_key)

    def open_path(self, path: str) -> None:
        path = os.path.abspath(path)
        if not loader.is_supported(path):
            self.statusBar().showMessage(f"Unsupported file type: {Path(path).suffix}", 6000)
            return
        self._leave_crop_mode()
        if self.view.is_measuring():
            self.view.stop_measure()
        self._flush_save()
        self.settings.setValue("last_dir", os.path.dirname(path))
        self.path = path
        self.half = self.full = None
        self._preview_cache = None
        self._last_preview = None
        self._showing_full = False
        self.show_original = False
        self.a_before.blockSignals(True)
        self.a_before.setChecked(False)
        self.a_before.blockSignals(False)
        self.state = load_sidecar(path)
        self.undo_stack.clear()
        self.redo_stack.clear()
        self._gesture_base = None
        self.panel.set_state(self.state)
        self.setWindowTitle(f"{Path(path).name} — {APP_NAME}")
        self.lbl_info.setText(f"Opening {Path(path).name}…")
        self.view.clear()
        self.render_preview.cancel()
        self.render_full.cancel()
        self._sync_folder(path)
        self._update_actions()

        task = LoadTask(path, still_wanted=lambda p: p == self.path)
        task.signals.half.connect(self._on_half)
        task.signals.full.connect(self._on_full)
        task.signals.failed.connect(self._on_load_failed)
        self._track(task)
        self.pool.start(task)

    def _track(self, task) -> None:
        """Hold a runnable (and its signal object) until it has finished and its results were delivered."""
        now = time.monotonic()
        if len(self._tasks) > 300:
            self._tasks = [t for t in self._tasks if not (t.done and now - t.t_done > 5.0)]
        self._tasks.append(task)

    def _sync_folder(self, path: str) -> None:
        d = os.path.dirname(path)
        files = self._list_folder(d)
        if files != self.folder_files:
            self.folder_files = files
            self._folder_token += 1
            token = self._folder_token
            self.filmstrip.blockSignals(True)
            self.filmstrip.clear()
            for p in files:
                it = QListWidgetItem(os.path.basename(p))
                it.setData(Qt.ItemDataRole.UserRole, p)
                it.setSizeHint(QSize(124, 112))
                it.setToolTip(p)
                self._mark_item(it, p)
                self.filmstrip.addItem(it)
            self.filmstrip.blockSignals(False)
            for p in files:
                t = ThumbTask(p, 160)
                t.signals.ready.connect(lambda pp, img, tok=token: self._on_thumb(tok, pp, img))
                self._track(t)
                self.thumb_pool.start(t)
        cur = self.filmstrip.currentItem()
        if path in files and not (cur is not None and cur.data(Qt.ItemDataRole.UserRole) == path):
            self.filmstrip.blockSignals(True)
            self.filmstrip.setCurrentRow(files.index(path))
            self.filmstrip.blockSignals(False)
        if self.filmstrip.currentItem() is not None:
            self.filmstrip.scrollToItem(self.filmstrip.currentItem())

    def _mark_item(self, item: QListWidgetItem, path: str) -> None:
        name = os.path.basename(path)
        item.setText(("• " if sidecar_path(path).exists() else "") + name)

    def _on_thumb(self, token: int, path: str, img) -> None:
        if token != self._folder_token:
            return
        try:
            i = self.folder_files.index(path)
        except ValueError:
            return
        self.filmstrip.item(i).setIcon(untinted_icon(QPixmap.fromImage(img)))

    def _filmstrip_changed(self, cur: QListWidgetItem, _prev) -> None:
        if cur is not None:
            p = cur.data(Qt.ItemDataRole.UserRole)
            if p and p != self.path:
                self.open_path(p)

    def _step(self, d: int) -> None:
        if self.path in self.folder_files:
            i = self.folder_files.index(self.path) + d
            if 0 <= i < len(self.folder_files):
                self.open_path(self.folder_files[i])

    # ---- load results
    def _on_half(self, path: str, img: loader.LoadedImage) -> None:
        if path != self.path:
            return
        self.half = img
        self._first_paint()

    def _on_full(self, path: str, img: loader.LoadedImage) -> None:
        if path != self.path:
            return
        self.full = img
        self.half = self.half or img
        self._preview_cache = None
        if self._last_preview is None:
            self._first_paint()
        else:
            self.request_render()
        self._update_info()

    def _first_paint(self) -> None:
        self.stack.setCurrentWidget(self.view)
        self._update_info()
        self.request_render()

    def _on_load_failed(self, path: str, msg: str) -> None:
        if path != self.path:
            return
        self.lbl_info.setText(f"⚠ {msg}")
        QMessageBox.warning(self, APP_NAME, msg)

    # ================================================================== rendering
    def _source(self) -> loader.LoadedImage | None:
        return self.full or self.half

    def _full_long_edge(self) -> int:
        if self.full is not None:
            return self.full.long_edge
        return 2 * self.half.long_edge if self.half is not None and self.half.half_size else self.half.long_edge

    def _preview_source(self) -> tuple[np.ndarray, float]:
        src = self._source()
        st = self._render_state()
        # size the preview so the *finished* picture is about preview_edge long, whatever the
        # desqueeze and crop do to it. In steps, so dragging a slider can reuse the preview
        sh, sw = src.linear.shape[:2]
        grow = max(pipeline.geometry_size(sw, sh, st)) / max(sh, sw)
        grow = 2.0 ** (np.ceil(np.log2(grow) * 4 - 1e-6) / 4)
        if self._gesture_base is not None:  # a control is being dragged: speed first, sharp on release
            grow *= 2
        edge = min(max(int(round(self.preview_edge / grow)), 1), max(sh, sw))
        if self._preview_cache is None or self._preview_cache[0] is not src.linear:
            self._preview_cache = (src.linear, {})
        sizes = self._preview_cache[1]
        if edge not in sizes:
            if len(sizes) >= 4:
                sizes.pop(next(iter(sizes)))
            arr, _ = loader.make_preview(src.linear, edge)
            sizes[edge] = (arr, max(arr.shape[:2]) / self._full_long_edge())
        return sizes[edge]

    def _render_state(self) -> EditState:
        if self.show_original:
            s = EditState()
            s.rotate, s.flip_h, s.flip_v = self.state.rotate, self.state.flip_h, self.state.flip_v
            for f in (*CROP_FIELDS, *LENS_FIELDS):  # "before" keeps the framing; it's not part of the grade
                setattr(s, f, getattr(self.state, f))
        else:
            s = self.state
        if self.crop_mode:  # show everything; the frame is drawn on top
            s = s.copy()
            s.crop = [0.0, 0.0, 1.0, 1.0]
        return s

    def _logical_size(self) -> tuple[int, int]:
        h = self._full_long_edge()
        src = self._source()
        sh, sw = src.linear.shape[:2]
        k = h / max(sh, sw)
        w_, h_ = int(round(sw * k)), int(round(sh * k))
        return pipeline.geometry_size(w_, h_, self._render_state())

    def request_render(self) -> None:
        if self._source() is None:
            return
        arr, scale = self._preview_source()
        self._t_request = time.perf_counter()
        self.render_full.cancel()
        self.render_preview.request(arr, self._render_state(), scale)
        self._settle.start()

    def _on_preview(self, d: np.ndarray, scale: float) -> None:
        lw, lh = self._logical_size()
        if abs(np.log((d.shape[1] / d.shape[0]) / (lw / lh))) > 0.3:
            return  # rendered before a rotate or a big change of shape; the right one is on its way
        self.lbl_time.setText(f"render {1000 * (time.perf_counter() - self._t_request):.0f} ms   ")
        self._last_preview = d
        self._showing_full = False
        self._display(d)
        self.panel.set_histogram(pipeline.histogram(d))

    def _needs_full(self) -> bool:
        if self.full is None or self.view.is_fit() or not self.view.has_image():
            return False
        return self.view.zoom() > self._preview_source()[1] * 1.05

    def _render_full_if_needed(self) -> None:
        if not self._showing_full and self._needs_full():
            self.render_full.request(self.full.linear, self._render_state(), 1.0)

    def _on_full_render(self, d: np.ndarray, scale: float) -> None:
        self._showing_full = True
        self._display(d)

    def _display(self, d: np.ndarray) -> None:
        u8 = pipeline.to_uint8(d)
        if self.clip_overlay:
            hi, lo = pipeline.clipping_masks(d)
            u8[hi] = theme.CLIP_HIGH
            u8[lo] = theme.CLIP_LOW
        self.view.set_image(to_qimage(u8), self._logical_size())
        self._show_crop_frame()
        self._update_info()

    def _on_render_failed(self, tb: str) -> None:
        self.statusBar().showMessage("Render failed — see terminal", 8000)
        print(tb)

    def _on_zoom(self, z: float) -> None:
        self.lbl_zoom.setText(f"{z * 100:.0f}%")
        if self.view.has_image():
            self._settle.start()

    def _update_info(self) -> None:
        src = self._source()
        if src is None or self.path is None:
            return
        h, w = src.linear.shape[:2]
        if self.full is None and src.half_size:
            h, w = h * 2, w * 2
        kind = "RAW" if src.raw else Path(self.path).suffix.lstrip(".").upper()
        extra = ""
        if src.raw:
            extra = f" · baseline {src.baseline_ev:+.2f} EV" + ("" if self.full else " · loading full size…")
        n = len(self.folder_files)
        idx = f"{self.folder_files.index(self.path) + 1}/{n}  " if self.path in self.folder_files else ""
        ow, oh = pipeline.geometry_size(w, h, self.state)
        size = f"{w}×{h}" if (ow, oh) == (w, h) else f"{w}×{h} → {ow}×{oh}"
        self.lbl_info.setText(f"{idx}{Path(self.path).name}  ·  {size}  ·  {kind}{extra}")
        lens = ""
        if (ow, oh) != (w, h):
            lens = f"Output {ow}×{oh} ({ow / oh:.2f}:1)"
        self.panel.set_lens_info(lens)

    # ================================================================== editing
    def _on_edited(self, field: str, value) -> None:
        if self.show_original:
            self.a_before.setChecked(False)
        before = self.state.copy() if self._gesture_base is None else None
        cur = getattr(self.state, field)
        setattr(self.state, field, [*value] if isinstance(cur, list) else value)
        if before is not None and before != self.state:  # a change that arrived outside a gesture
            self._push_undo(before)
        self._changed()

    def _changed(self) -> None:
        self.request_render()
        self._save_timer.start()
        self._update_actions()

    def _push_undo(self, snapshot: EditState | None) -> None:
        if snapshot is not None:
            self.undo_stack.append(snapshot)
            self.undo_stack[:] = self.undo_stack[-200:]
            self.redo_stack.clear()

    def _begin_gesture(self) -> None:
        if self._gesture_base is None:
            self._gesture_base = self.state.copy()

    def _end_gesture(self) -> None:
        base, self._gesture_base = self._gesture_base, None
        if base is not None and base != self.state:
            self._push_undo(base)
            self._update_actions()
            self.request_render()  # the drag used a smaller preview

    def _mutate(self, fn) -> None:
        """One undoable change made by code (a button, a menu) instead of a control."""
        before = self.state.copy()
        fn(self.state)
        if before != self.state:
            self._push_undo(before)
        self.panel.set_state(self.state)
        self._changed()

    def undo(self) -> None:
        if self.undo_stack:
            self.redo_stack.append(self.state.copy())
            self.state = self.undo_stack.pop()
            self.panel.set_state(self.state)
            self._changed()

    def redo(self) -> None:
        if self.redo_stack:
            self.undo_stack.append(self.state.copy())
            self.state = self.redo_stack.pop()
            self.panel.set_state(self.state)
            self._changed()

    def reset_all(self) -> None:
        self._mutate(lambda s: self._copy_into(s, EditState()))

    @staticmethod
    def _copy_into(dst: EditState, src: EditState) -> None:
        for k, v in src.to_dict().items():
            setattr(dst, k, v)

    def _reset_group(self, fields: list[str]) -> None:
        default = EditState()

        def apply(s: EditState) -> None:
            for f in fields:
                v = getattr(default, f)
                setattr(s, f, [*v] if isinstance(v, list) else v)

        self._mutate(apply)

    def _auto_exposure(self) -> None:
        src = self._source()
        if src is None:
            return
        ev = round(loader.suggest_exposure(src.linear) / 0.05) * 0.05
        self._mutate(lambda s: setattr(s, "exposure", float(np.clip(ev, -5, 5))))

    def _geom(self, field: str, delta: int = 0) -> None:
        def apply(s: EditState) -> None:
            if field == "rotate":
                # flips are applied after the rotation, so on a mirrored picture it runs the other way
                s.rotate = (s.rotate + (-delta if s.flip_h != s.flip_v else delta)) % 4
                s.crop = cropmath.turned(s.crop, clockwise=delta > 0)
            else:
                setattr(s, field, not getattr(s, field))
                s.angle = -s.angle or 0.0
                s.crop = cropmath.mirrored(s.crop, horizontally=field == "flip_h")

        self._mutate(apply)

    # ---- crop and straighten
    def _crop_canvas(self) -> tuple[int, int]:
        """Size of the straightened, uncropped picture, in full-resolution pixels."""
        s = self.state.copy()
        s.crop = [0.0, 0.0, 1.0, 1.0]
        long_edge = self._full_long_edge()
        sh, sw = self._source().linear.shape[:2]
        k = long_edge / max(sh, sw)
        return pipeline.geometry_size(int(round(sw * k)), int(round(sh * k)), s)

    def _crop_frame(self) -> tuple[float, float, float, float]:
        W, H = self._crop_canvas()
        x, y, w, h = self.state.crop
        return x * W, y * H, w * W, h * H

    def _crop_aspect(self) -> float | None:
        W, H = self._crop_canvas()
        _x, _y, w, h = self._crop_frame()
        portrait = h > w if abs(h - w) > 1 else None
        return cropmath.locked_aspect(self.state.crop_ratio, W, H, portrait)

    def _show_crop_frame(self) -> None:
        if self.crop_mode:
            self.view.set_crop(self._crop_frame(), self._crop_aspect())

    def set_crop_mode(self, on: bool) -> None:
        on = bool(on and self._source() is not None)
        self.panel.show_crop_mode(on)
        if on == self.crop_mode:
            return
        if self.view.is_measuring():
            self.view.stop_measure()
        if on:
            self._crop_before = (self.state.angle, list(self.state.crop), self.state.crop_ratio)
        self.crop_mode = on
        if not on:
            self.view.end_crop()
        self.render_preview.cancel()  # the picture on show changes size; don't mix the two
        self.render_full.cancel()
        self.view.fit()
        self.request_render()
        self.view.setFocus()
        if on:
            self.statusBar().showMessage("Drag the frame or its edges. Enter or Done keeps it, Esc puts it back.", 15000)
        else:
            self.statusBar().clearMessage()

    def _leave_crop_mode(self) -> None:
        """Without rendering, for when another photo is about to be shown."""
        if self.crop_mode:
            self.crop_mode = False
            self.view.end_crop()
            self.panel.show_crop_mode(False)

    def _crop_cancel(self) -> None:
        angle, crop, ratio = self._crop_before or (0.0, [0.0, 0.0, 1.0, 1.0], "free")

        def back(s: EditState) -> None:
            s.angle, s.crop, s.crop_ratio = angle, list(crop), ratio

        self._mutate(back)
        self.set_crop_mode(False)

    def _set_frame(self, frame: tuple, s: EditState) -> None:
        W, H = self._crop_canvas()
        x, y = min(max(frame[0] / W, 0.0), 0.999), min(max(frame[1] / H, 0.0), 0.999)
        s.crop = [x, y, min(max(frame[2] / W, 0.001), 1 - x), min(max(frame[3] / H, 0.001), 1 - y)]

    def _crop_dragged(self, frame: tuple) -> None:
        # nothing to render: the whole picture is already on show and the view draws the frame
        self._set_frame(frame, self.state)
        self._save_timer.start()
        self._update_info()

    def _crop_ratio(self, key: str) -> None:
        if self._source() is None:
            return
        self.set_crop_mode(True)
        W, H = self._crop_canvas()
        x, y, w, h = self._crop_frame()

        def apply(s: EditState) -> None:
            s.crop_ratio = key
            a = cropmath.locked_aspect(key, W, H, h > w if abs(h - w) > 1 else None)
            if a is not None:
                self._set_frame(cropmath.fit_aspect(a, W, H, (x + w / 2, y + h / 2)), s)

        self._mutate(apply)

    def _crop_turn(self) -> None:
        if self._source() is None:
            return
        self.set_crop_mode(True)
        W, H = self._crop_canvas()
        x, y, w, h = self._crop_frame()
        self._mutate(lambda s: self._set_frame(cropmath.fit_aspect(h / w, W, H, (x + w / 2, y + h / 2)), s))

    def start_level_line(self) -> None:
        if self._source() is None:
            return
        self.view.start_measure(line=True)
        self.statusBar().showMessage("Draw along something that should be level or upright. Esc cancels.", 30000)

    def _line_drawn(self, a, b) -> None:
        angle = round(self.state.angle + cropmath.level_angle(b.x() - a.x(), b.y() - a.y()), 2)
        if abs(angle) > ANGLE_MAX:
            self.statusBar().showMessage(f"That needs {angle:.1f}°, more than the {ANGLE_MAX:.0f}° limit. Try rotating first.", 8000)
            return
        self._mutate(lambda s: setattr(s, "angle", angle))
        self.statusBar().showMessage(f"Straightened to {angle:+.2f}°.", 5000)

    # ---- looks
    def copy_look(self) -> None:
        self._look = self.state.copy()
        self._update_actions()
        self.statusBar().showMessage("Look copied. Select photos in the filmstrip and Paste look.", 5000)

    def paste_look(self) -> None:
        if self._look is None or self.path is None:
            return
        look = self._look
        selected = [it.data(Qt.ItemDataRole.UserRole) for it in self.filmstrip.selectedItems()]
        others = [p for p in selected if p != self.path]
        self._mutate(lambda s: self._copy_into(s, apply_look(s, look)))
        done = 0
        for p in others:
            try:
                save_sidecar(p, apply_look(load_sidecar(p), look))
                done += 1
            except OSError as e:
                self.statusBar().showMessage(f"Couldn't write {os.path.basename(p)}: {e}", 6000)
        for i, p in enumerate(self.folder_files):
            self._mark_item(self.filmstrip.item(i), p)
        self.statusBar().showMessage(f"Look pasted to this photo and {done} other{'s' if done != 1 else ''}.", 5000)

    def start_lens_measure(self) -> None:
        if self._source() is None:
            self.statusBar().showMessage("Open a photo first.", 4000)
            return
        self.set_crop_mode(False)
        self.view.start_measure()
        self.statusBar().showMessage(
            "Drag from corner to corner so the ring fits something round that faces the camera. Esc cancels.", 30000
        )

    def _lens_measured(self, r) -> None:
        sh, sw = self._source().linear.shape[:2]
        vertical = pipeline.squeezed_vertically(sw, sh, self.state) != bool(self.state.rotate % 2)
        v = lenses.measured_squeeze(r.width(), r.height(), self.state.squeeze, vertical)
        if not 1.02 <= v <= SQUEEZE_MAX:
            self.statusBar().showMessage(
                f"That works out to {v:.2f}×, which isn't a likely squeeze. Try something rounder, facing the camera.", 9000
            )
            return
        self.panel.set_measured(v)
        self.statusBar().showMessage(f"Measured {v:.3f}×. Fine-tune with − and +, or save it as your lens.", 9000)

    def apply_lens_to_selected(self) -> None:
        if self.path is None:
            return
        selected = [it.data(Qt.ItemDataRole.UserRole) for it in self.filmstrip.selectedItems()]
        others = [p for p in selected if p != self.path]
        if not others:
            self.statusBar().showMessage("Select the other photos in the filmstrip first (Ctrl- or Shift-click).", 6000)
            return
        done = 0
        for p in others:
            try:
                s = load_sidecar(p)
                for f in LENS_FIELDS:
                    setattr(s, f, getattr(self.state, f))
                save_sidecar(p, s)
                done += 1
            except OSError as e:
                self.statusBar().showMessage(f"Couldn't write {os.path.basename(p)}: {e}", 6000)
        for i, p in enumerate(self.folder_files):
            self._mark_item(self.filmstrip.item(i), p)
        self.statusBar().showMessage(f"Lens setting applied to {done} photo{'s' if done != 1 else ''}.", 5000)

    def save_look_file(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save look", str(Path.home() / "look.phlook"), "Looks (*.phlook)")
        if path:
            try:
                Path(path).write_text(json.dumps({"app": "phosphor-photo", "look": self.state.to_dict()}, indent=1))
            except OSError as e:
                QMessageBox.warning(self, APP_NAME, f"Couldn't save: {e}")

    def load_look_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Apply look", str(Path.home()), "Looks (*.phlook)")
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text())
            look = EditState.from_dict(data["look"])
        except (OSError, ValueError, KeyError, TypeError) as e:
            QMessageBox.warning(self, APP_NAME, f"That doesn't look like a Phosphor Photo look file: {e}")
            return
        self._mutate(lambda s: self._copy_into(s, apply_look(s, look)))

    # ---- toggles
    def _toggle_original(self, on: bool) -> None:
        self.show_original = on
        self.request_render()

    def _toggle_clip(self, on: bool) -> None:
        self.clip_overlay = on
        if self._last_preview is not None:
            self._display(self._last_preview)
        self.request_render()

    def _set_preview_edge(self, edge: int) -> None:
        self.preview_edge = edge
        self.settings.setValue("preview_edge", edge)
        self._preview_cache = None
        self.request_render()

    # ================================================================== sidecar
    def _save_sidecar_now(self) -> None:
        if self.path is None:
            return
        try:
            save_sidecar(self.path, self.state)
        except OSError as e:
            if not self._save_warned:
                self._save_warned = True
                self.statusBar().showMessage(f"Can't save edits next to the photo ({e}). Edits live until you close it.", 10000)
            return
        if self.path in self.folder_files:
            i = self.folder_files.index(self.path)
            self._mark_item(self.filmstrip.item(i), self.path)

    def _flush_save(self) -> None:
        if self._save_timer.isActive():
            self._save_timer.stop()
            self._save_sidecar_now()

    # ================================================================== export
    def export_dialog(self) -> None:
        if self.path is None:
            return
        p = Path(self.path)
        dlg = ExportDialog(self, str(p.with_name(p.stem + "-edit.jpg")))
        if dlg.exec() != ExportDialog.DialogCode.Accepted:
            return
        dest = dlg.destination()
        if not dest:
            return
        if Path(dest).resolve() == p.resolve():
            QMessageBox.warning(self, APP_NAME, "That would overwrite the original. Pick another name.")
            return
        if Path(dest).exists() and QMessageBox.question(
            self, APP_NAME, f"{Path(dest).name} exists. Replace it?"
        ) != QMessageBox.StandardButton.Yes:
            return
        src = self._source()
        task = ExportTask(self.path, self.full.linear if self.full else None, src.baseline_ev, self.state, dest, dlg.options())
        task.signals.done.connect(lambda out: self.statusBar().showMessage(f"Exported {out}", 10000))
        task.signals.failed.connect(lambda msg: QMessageBox.warning(self, APP_NAME, f"Export failed: {msg}"))
        self._track(task)
        self.statusBar().showMessage("Exporting…")
        QThreadPool.globalInstance().start(task)

    def export_selected(self) -> None:
        if self.path is None:
            return
        if self._batch is not None:
            if QMessageBox.question(self, APP_NAME, "An export is running. Stop it after the current photo?") == QMessageBox.StandardButton.Yes:
                if self._batch is not None:
                    self._batch.stop()
            return
        photos = [it.data(Qt.ItemDataRole.UserRole) for it in self.filmstrip.selectedItems()]
        photos = [p for p in self.folder_files if p in set(photos)]  # folder order
        if len(photos) < 2:
            self.statusBar().showMessage("Select two or more photos in the filmstrip first (Ctrl- or Shift-click).", 6000)
            return
        dlg = ExportDialog(self, os.path.join(os.path.dirname(self.path), "exports"), count=len(photos))
        if dlg.exec() != ExportDialog.DialogCode.Accepted or not dlg.destination():
            return
        self.run_batch(photos, dlg.destination(), dlg.options())

    def run_batch(self, photos: list[str], folder: str, opts) -> None:
        self._save_timer.stop()
        self._save_sidecar_now()  # the batch reads the edits from disk
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as e:
            QMessageBox.warning(self, APP_NAME, f"Can't use that folder: {e}")
            return
        task = self._batch = BatchExportTask(photos, folder, opts)
        task.signals.progress.connect(
            lambda i, n, name: self.statusBar().showMessage(f"Exporting {i + 1} of {n}: {name}   (Ctrl+Shift+E to stop)")
        )
        task.signals.finished.connect(lambda n, bad, stopped: self._batch_done(n, bad, stopped, folder))
        self._track(task)
        QThreadPool.globalInstance().start(task)

    def _batch_done(self, n: int, problems: list, stopped: bool, folder: str) -> None:
        self._batch = None
        self.statusBar().showMessage(f"{'Stopped. ' if stopped else ''}Exported {n} photo{'s' if n != 1 else ''} to {folder}", 15000)
        if problems:
            more = f"\n…and {len(problems) - 12} more" if len(problems) > 12 else ""
            QMessageBox.warning(self, APP_NAME, "Some photos couldn't be exported:\n\n" + "\n".join(problems[:12]) + more)

    # ================================================================== misc
    def about(self) -> None:
        QMessageBox.about(
            self,
            f"About {APP_NAME}",
            f"<b>{APP_NAME}</b> {__version__}<br>A RAW and JPG editing and grading station.<br><br>"
            "Free software, GPL-3.0-or-later. Copyright © 2026 Dennis Godowsky.<br>"
            "RAW decoding by LibRaw. Icons: Phosphor Icons (MIT).<br>"
            "Your photos are never modified: edits are saved beside them as .phph files.",
        )

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if u.isLocalFile():
                p = u.toLocalFile()
                if os.path.isdir(p):
                    files = self._list_folder(p)
                    if files:
                        self.open_path(files[0])
                        return
                elif loader.is_supported(p):
                    self.open_path(p)
                    return

    def closeEvent(self, e):
        self._flush_save()
        if self._batch is not None:
            self._batch.stop()
        self.settings.setValue("geometry", self.saveGeometry())
        self.render_preview.shutdown()
        self.render_full.shutdown()
        e.accept()
