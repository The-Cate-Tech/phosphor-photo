# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Work that must not block the window: decoding, rendering, thumbnails, exporting."""

from __future__ import annotations

import time
import traceback
from typing import Callable

import numpy as np
from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal
from PySide6.QtGui import QImage

from ..core import loader, pipeline
from ..core.edits import EditState
from ..core.export import ExportOptions, export_image


def to_qimage(rgb8: np.ndarray) -> QImage:
    """uint8 (H,W,3) -> an independent QImage (copied, so the numpy buffer can go away)."""
    rgb8 = np.ascontiguousarray(rgb8)
    h, w, _ = rgb8.shape
    return QImage(rgb8.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()


# ------------------------------------------------------------------ rendering
class _RenderSignals(QObject):
    done = Signal(int, object, float, str)  # generation, picture or None, scale, error


class _RenderJob(QRunnable):
    def __init__(self, gen: int, src: np.ndarray, state: EditState, scale: float):
        super().__init__()
        self.setAutoDelete(False)
        self.signals = _RenderSignals()
        self._args = (gen, src, state, scale)

    def run(self) -> None:
        gen, src, state, scale = self._args
        try:
            out = pipeline.render(src, state, scale=scale)
            self.signals.done.emit(gen, out, scale, "")
        except Exception:  # a bad edit must never kill the app; the message goes to the status bar
            self.signals.done.emit(gen, None, scale, traceback.format_exc(limit=3))


class RenderController(QObject):
    """One render at a time, always the newest request: while a render runs, newer requests
    replace each other, and only the latest is started afterwards. Stale results are dropped."""

    result = Signal(object, float)  # picture, scale
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self._gen = 0
        self._pending: tuple | None = None
        self._busy = False
        self._job: _RenderJob | None = None

    def request(self, src: np.ndarray, state: EditState, scale: float) -> None:
        self._gen += 1
        self._pending = (self._gen, src, state.copy(), scale)
        if not self._busy:
            self._kick()

    def cancel(self) -> None:
        self._gen += 1
        self._pending = None

    def _kick(self) -> None:
        if self._pending is None:
            return
        gen, src, state, scale = self._pending
        self._pending = None
        self._busy = True
        self._job = _RenderJob(gen, src, state, scale)
        self._job.signals.done.connect(self._finished)
        self._pool.start(self._job)

    def _finished(self, gen: int, out, scale: float, err: str) -> None:
        self._busy = False
        if err:
            self.failed.emit(err)
        elif gen == self._gen and out is not None:
            self.result.emit(out, scale)
        self._kick()


# ------------------------------------------------------------------ loading
class _LoadSignals(QObject):
    half = Signal(str, object)
    full = Signal(str, object)
    failed = Signal(str, str)


class _Tracked(QRunnable):
    """Base for one-shot jobs the window keeps alive until they're done."""

    def __init__(self):
        super().__init__()
        self.setAutoDelete(False)
        self.done = False
        self.t_done = 0.0

    def _finish(self) -> None:
        self.done, self.t_done = True, time.monotonic()


class LoadTask(_Tracked):
    """Decode a photo. RAWs come in twice: a fast half-size decode to show something at once,
    then the full decode. Everything else comes in once, as the full image."""

    def __init__(self, path: str, still_wanted: Callable[[str], bool]):
        super().__init__()
        self.path = path
        self.signals = _LoadSignals()
        self._wanted = still_wanted

    def run(self) -> None:
        try:
            self._run()
        finally:
            self._finish()

    def _run(self) -> None:
        path = self.path
        if not self._wanted(path):
            return
        try:
            baseline = None
            if loader.is_raw(path):
                half = loader.load_image(path, half=True)
                baseline = half.baseline_ev
                self.signals.half.emit(path, half)
                if not self._wanted(path):
                    return
            full = loader.load_image(path, half=False, baseline_ev=baseline)
            self.signals.full.emit(path, full)
        except loader.LoadError as e:
            self.signals.failed.emit(path, str(e))
        except Exception as e:
            self.signals.failed.emit(path, f"unexpected error: {e}")


class _ThumbSignals(QObject):
    ready = Signal(str, QImage)


class ThumbTask(_Tracked):
    def __init__(self, path: str, size: int = 160):
        super().__init__()
        self.path, self.size = path, size
        self.signals = _ThumbSignals()

    def run(self) -> None:
        try:
            arr = loader.load_thumbnail(self.path, self.size)
            self.signals.ready.emit(self.path, to_qimage(arr))
        finally:
            self._finish()


# ------------------------------------------------------------------ exporting
class _ExportSignals(QObject):
    done = Signal(str)
    failed = Signal(str)


class ExportTask(_Tracked):
    def __init__(self, source_path: str, linear_full: np.ndarray | None, baseline_ev: float,
                 state: EditState, dest: str, opts: ExportOptions):  # fmt: skip
        super().__init__()
        self.signals = _ExportSignals()
        self._a = (source_path, linear_full, baseline_ev, state.copy(), dest, opts)

    def run(self) -> None:
        source, linear, baseline, state, dest, opts = self._a
        try:
            if linear is None:
                linear = loader.load_image(source, half=False, baseline_ev=baseline).linear
            out = export_image(linear, state, dest, opts, source_path=source)
            self.signals.done.emit(str(out))
        except Exception as e:
            self.signals.failed.emit(str(e))
        finally:
            self._finish()
