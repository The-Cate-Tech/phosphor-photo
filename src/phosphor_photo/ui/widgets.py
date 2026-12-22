# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Custom controls: slider rows, collapsible sections, colour wheels, a curve editor, a histogram."""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QConicalGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSlider,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..core import curves
from . import icons, theme


# ------------------------------------------------------------------ sliders
class _Nudge(QToolButton):
    """A small − / + button. Click = one step, Shift+click = ten steps, hold to repeat."""

    def __init__(self, text: str, parent=None):
        super().__init__(parent)
        self.setText(text)
        self.setFixedSize(20, 18)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAutoRepeat(False)  # SliderRow repeats itself so a hold is one undo step
        self.setStyleSheet(
            f"QToolButton {{ background:{theme.BTN}; border:1px solid {theme.BTN_EDGE}; border-radius:3px;"
            f" color:{theme.LABEL}; padding:0; font-size:13px; }}"
            f"QToolButton:hover {{ border-color:{theme.ACCENT}; color:{theme.HOVER_FG}; }}"
            f"QToolButton:pressed {{ background:{theme.SELECT_BG}; }}"
        )


class _Slider(QSlider):
    """Double-click resets. The wheel only acts once the slider has focus, so scrolling the
    side panel with the mouse over a slider doesn't quietly change the picture."""

    doubleClicked = Signal()

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def mouseDoubleClickEvent(self, e):
        self.doubleClicked.emit()

    def wheelEvent(self, e):
        if self.hasFocus():
            super().wheelEvent(e)
        else:
            e.ignore()


class SliderRow(QWidget):
    changed = Signal(float)  # on every move
    pressed = Signal()
    released = Signal()

    def __init__(self, label: str, lo: float, hi: float, default: float = 0.0, step: float = 1.0,
                 decimals: int = 0, suffix: str = "", parent=None):  # fmt: skip
        super().__init__(parent)
        self._lo, self._step, self._default = lo, step, default
        self._decimals, self._suffix = decimals, suffix
        self._slider = _Slider(Qt.Orientation.Horizontal)
        self._slider.setRange(0, int(round((hi - lo) / step)))
        self._name = QLabel(label)
        self._name.setObjectName("dim")
        self._value = QLabel()
        self._value.setObjectName("value")
        self._value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.addWidget(self._name)
        top.addStretch(1)
        top.addWidget(self._value)
        self._minus, self._plus = _Nudge("−"), _Nudge("+")
        self._top = top
        top.addSpacing(4)
        top.addWidget(self._minus)
        top.addWidget(self._plus)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 1, 0, 1)
        lay.setSpacing(0)
        lay.addLayout(top)
        lay.addWidget(self._slider)
        self._slider.valueChanged.connect(self._moved)
        self._slider.sliderPressed.connect(self.pressed)
        self._slider.sliderReleased.connect(self.released)
        self._slider.doubleClicked.connect(self.reset)
        # nudge buttons: first step at once, then repeat after a short hold
        self._dir = 0
        self._mult = 1
        self._repeat = QTimer(self)
        self._repeat.setInterval(55)
        self._repeat.timeout.connect(self._nudge_tick)
        self._hold = QTimer(self)
        self._hold.setSingleShot(True)
        self._hold.setInterval(380)
        self._hold.timeout.connect(self._repeat.start)
        for b, d in ((self._minus, -1), (self._plus, 1)):
            b.pressed.connect(lambda d=d: self._nudge_start(d))
            b.released.connect(self._nudge_stop)
            b.setToolTip("Click: one step · Shift+click: ten steps · hold to repeat")
        self.setToolTip("Double-click to reset")
        self.set_value(default, emit=False)

    def use_entry(self, w: QWidget) -> None:
        """Show a typed-entry widget in place of the plain number."""
        self._top.insertWidget(self._top.indexOf(self._value), w)
        self._value.hide()

    def _to_slider(self, v: float) -> int:
        return int(round((v - self._lo) / self._step))

    def value(self) -> float:
        return self._lo + self._slider.value() * self._step

    def _fmt(self, v: float) -> str:
        s = f"{v:+.{self._decimals}f}" if self._lo < 0 else f"{v:.{self._decimals}f}"
        if self._decimals == 0 and v == 0:
            s = "0"
        return s + self._suffix

    def _moved(self, _):
        v = self.value()
        self._value.setText(self._fmt(v))
        self.changed.emit(v)

    def set_value(self, v: float, emit: bool = False) -> None:
        self._slider.blockSignals(not emit)
        self._slider.setValue(self._to_slider(v))
        self._slider.blockSignals(False)
        self._value.setText(self._fmt(self.value()))
        if emit:
            self.changed.emit(self.value())

    def _nudge_start(self, direction: int) -> None:
        self._dir = direction
        self._mult = 10 if QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier else 1
        self.pressed.emit()  # one undo step for the whole press-and-hold
        self._nudge_tick()
        self._hold.start()

    def _nudge_tick(self) -> None:
        self._slider.setValue(self._slider.value() + self._dir * self._mult)

    def _nudge_stop(self) -> None:
        if self._dir:
            self._hold.stop()
            self._repeat.stop()
            self._dir = 0
            self.released.emit()

    def nudge(self, direction: int, multiplier: int = 1) -> None:
        """One complete nudge (used by tests and keyboard code)."""
        self._dir, self._mult = direction, multiplier
        self.pressed.emit()
        self._nudge_tick()
        self._dir = 0
        self.released.emit()

    def reset(self) -> None:
        if abs(self.value() - self._default) > 1e-9:
            self.pressed.emit()
            self.set_value(self._default, emit=True)
            self.released.emit()


# ------------------------------------------------------------------ collapsible section
class Section(QWidget):
    resetRequested = Signal()

    def __init__(self, title: str, expanded: bool = True, resettable: bool = True, parent=None):
        super().__init__(parent)
        self._header = QFrame()
        self._header.setObjectName("sectionHeader")
        self._toggle = QToolButton()
        self._toggle.setStyleSheet("border:none; background:transparent;")
        self._label = QLabel(f"◉  {title.upper()}")
        self._label.setObjectName("sectionTitle")
        self._label.setMinimumWidth(40)  # a long title elides instead of widening the panel
        self._label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._label.setToolTip(title)
        hl = QHBoxLayout(self._header)
        hl.setContentsMargins(6, 3, 6, 3)
        hl.addWidget(self._toggle)
        hl.addWidget(self._label, 1)
        if resettable:
            r = QPushButton()
            r.setObjectName("flat")
            r.setIcon(icons.icon("ph.arrow-counter-clockwise", theme.DIM))
            r.setToolTip(f"Reset {title}")
            r.clicked.connect(self.resetRequested)
            hl.addWidget(r)
        self.body = QWidget()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(6, 6, 6, 8)
        self.body_layout.setSpacing(3)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 2)
        lay.setSpacing(0)
        lay.addWidget(self._header)
        lay.addWidget(self.body)
        self._toggle.clicked.connect(lambda: self.set_expanded(not self.body.isVisible()))
        self._header.mousePressEvent = lambda e: self.set_expanded(not self.body.isVisible())
        self.set_expanded(expanded)

    def set_expanded(self, on: bool) -> None:
        self.body.setVisible(on)
        self._toggle.setIcon(icons.icon("ph.caret-down" if on else "ph.caret-right", theme.DIM))

    def is_expanded(self) -> bool:
        return self.body.isVisible()

    def add(self, w):
        """Add a widget or a layout to the section body."""
        if isinstance(w, QLayout):
            self.body_layout.addLayout(w)
        else:
            self.body_layout.addWidget(w)
        return w


# ------------------------------------------------------------------ colour wheel
class ColorWheel(QWidget):
    """A hue disc with a puck. Position is (x, y) in [-1,1] with y pointing up; the angle is
    the hue (0 = red, to the right) and the distance from the centre is the strength."""

    changed = Signal(float, float)
    pressed = Signal()
    released = Signal()

    def __init__(self, size: int = 112, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._x = self._y = 0.0
        self.setToolTip("Drag to tint. Double-click to reset.")

    def set_xy(self, x: float, y: float) -> None:
        self._x, self._y = x, y
        self.update()

    def _radius(self) -> float:
        return min(self.width(), self.height()) / 2 - 7

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2)
        r = self._radius()
        g = QConicalGradient(c, 0)
        for i in range(13):
            g.setColorAt(i / 12, QColor.fromHsvF((i / 12) % 1.0, 0.85, 0.85))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawEllipse(c, r, r)
        rg = QRadialGradient(c, r)
        rg.setColorAt(0.0, QColor(200, 200, 205, 255))
        rg.setColorAt(1.0, QColor(200, 200, 205, 0))
        p.setBrush(QBrush(rg))
        p.drawEllipse(c, r, r)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(theme.PANEL_EDGE), 1.5))
        p.drawEllipse(c, r, r)
        p.setPen(QPen(QColor(0, 0, 0, 90), 1))
        p.drawLine(QPointF(c.x() - r, c.y()), QPointF(c.x() + r, c.y()))
        p.drawLine(QPointF(c.x(), c.y() - r), QPointF(c.x(), c.y() + r))
        pos = QPointF(c.x() + self._x * r, c.y() - self._y * r)
        p.setPen(QPen(QColor("#ffffff"), 1.6))
        p.setBrush(QColor(0, 0, 0, 120) if (self._x or self._y) else Qt.BrushStyle.NoBrush)
        p.drawEllipse(pos, 5.5, 5.5)

    def _set_from_mouse(self, pt: QPointF) -> None:
        c = QPointF(self.width() / 2, self.height() / 2)
        r = self._radius()
        x, y = (pt.x() - c.x()) / r, -(pt.y() - c.y()) / r
        n = math.hypot(x, y)
        if n > 1.0:
            x, y = x / n, y / n
        if n < 0.04:  # a snap to dead centre, so neutral is easy to hit
            x = y = 0.0
        self._x, self._y = x, y
        self.update()
        self.changed.emit(x, y)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.pressed.emit()
            self._set_from_mouse(e.position())

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.MouseButton.LeftButton:
            self._set_from_mouse(e.position())

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.released.emit()

    def mouseDoubleClickEvent(self, e):
        self.pressed.emit()
        self._x = self._y = 0.0
        self.update()
        self.changed.emit(0.0, 0.0)
        self.released.emit()


class WheelBox(QWidget):
    """A wheel plus a luminance slider: one of lift / gamma / gain."""

    changed = Signal(list)  # [x, y, lum]
    pressed = Signal()
    released = Signal()

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.wheel = ColorWheel()
        self.lum = SliderRow("Luminance", -100, 100, 0, 1)
        self._title = QLabel(title.upper())
        self._title.setObjectName("dim")
        self._title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        lay.addWidget(self._title)
        lay.addWidget(self.wheel, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(self.lum)
        self.wheel.changed.connect(lambda x, y: self.changed.emit([x, y, self.lum.value()]))
        self.lum.changed.connect(lambda v: self.changed.emit([self.wheel._x, self.wheel._y, v]))
        for w in (self.wheel, self.lum):
            w.pressed.connect(self.pressed)
            w.released.connect(self.released)

    def set_value(self, v) -> None:
        self.wheel.set_xy(v[0], v[1])
        self.lum.set_value(v[2])


# ------------------------------------------------------------------ tone curve
class CurveEditor(QWidget):
    changed = Signal(list)
    pressed = Signal()
    released = Signal()

    def __init__(self, side: int = 220, parent=None):
        super().__init__(parent)
        self.setFixedSize(side, side)
        self._pts: list[list[float]] = [[0.0, 0.0], [1.0, 1.0]]
        self._drag: int | None = None
        self._hist: np.ndarray | None = None
        self.setToolTip("Click to add a point · drag to move · double-click or right-click a point to remove")

    def set_points(self, pts) -> None:
        self._pts = [list(map(float, p)) for p in pts]
        self.update()

    def set_histogram(self, luma_hist: np.ndarray | None) -> None:
        self._hist = luma_hist
        self.update()

    # coordinate helpers: the plot has a small margin so end points stay grabbable
    def _plot(self) -> QRectF:
        m = 8
        return QRectF(m, m, self.width() - 2 * m, self.height() - 2 * m)

    def _to_px(self, x: float, y: float) -> QPointF:
        r = self._plot()
        return QPointF(r.left() + x * r.width(), r.bottom() - y * r.height())

    def _from_px(self, pt: QPointF) -> tuple[float, float]:
        r = self._plot()
        return (
            min(max((pt.x() - r.left()) / r.width(), 0.0), 1.0),
            min(max((r.bottom() - pt.y()) / r.height(), 0.0), 1.0),
        )

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._plot()
        p.fillRect(self.rect(), QColor(theme.INPUT_BG))
        if self._hist is not None and self._hist.max() > 0:
            h = np.log1p(self._hist.astype(np.float64))
            h = h / h.max()
            poly = QPolygonF([QPointF(r.left(), r.bottom())])
            n = len(h)
            for i, v in enumerate(h):
                poly.append(QPointF(r.left() + i / (n - 1) * r.width(), r.bottom() - v * r.height() * 0.9))
            poly.append(QPointF(r.right(), r.bottom()))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(138, 180, 255, 40))
            p.drawPolygon(poly)
        p.setPen(QPen(QColor(theme.PANEL_EDGE), 1))
        for i in range(5):
            f = i / 4
            p.drawLine(QPointF(r.left() + f * r.width(), r.top()), QPointF(r.left() + f * r.width(), r.bottom()))
            p.drawLine(QPointF(r.left(), r.top() + f * r.height()), QPointF(r.right(), r.top() + f * r.height()))
        p.setPen(QPen(QColor(theme.DISABLED), 1, Qt.PenStyle.DashLine))
        p.drawLine(self._to_px(0, 0), self._to_px(1, 1))
        ys = curves.monotone_cubic(self._pts, 256)
        path = QPainterPath(self._to_px(0, float(ys[0])))
        for i in range(1, 256):
            path.lineTo(self._to_px(i / 255, float(ys[i])))
        p.setPen(QPen(QColor(theme.ACCENT), 1.8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        for x, y in self._pts:
            p.setPen(QPen(QColor("#ffffff"), 1.4))
            p.setBrush(QColor(theme.PANEL_BG))
            p.drawEllipse(self._to_px(x, y), 4.2, 4.2)

    def _hit(self, pt: QPointF) -> int | None:
        for i, (x, y) in enumerate(self._pts):
            q = self._to_px(x, y)
            if math.hypot(q.x() - pt.x(), q.y() - pt.y()) <= 9:
                return i
        return None

    def _is_end(self, i: int) -> bool:
        return i == 0 or i == len(self._pts) - 1

    def mousePressEvent(self, e):
        pt = e.position()
        i = self._hit(pt)
        if e.button() == Qt.MouseButton.RightButton:
            if i is not None and not self._is_end(i):
                self.pressed.emit()
                del self._pts[i]
                self.update()
                self.changed.emit([list(p) for p in self._pts])
                self.released.emit()
            return
        if e.button() != Qt.MouseButton.LeftButton:
            return
        self.pressed.emit()
        if i is None:
            x, y = self._from_px(pt)
            xs = [p[0] for p in self._pts]
            if min(abs(x - v) for v in xs) < 0.02:  # too close to an existing point
                self.released.emit()
                return
            self._pts.append([x, y])
            self._pts.sort(key=lambda p: p[0])
            i = next(k for k, p in enumerate(self._pts) if p[0] == x)
        self._drag = i
        self.update()
        self.changed.emit([list(p) for p in self._pts])

    def mouseMoveEvent(self, e):
        if self._drag is None:
            return
        i = self._drag
        x, y = self._from_px(e.position())
        if self._is_end(i):
            x = self._pts[i][0]
        else:
            x = min(max(x, self._pts[i - 1][0] + 0.02), self._pts[i + 1][0] - 0.02)
        self._pts[i] = [x, y]
        self.update()
        self.changed.emit([list(p) for p in self._pts])

    def mouseReleaseEvent(self, e):
        if self._drag is not None:
            self._drag = None
            self.released.emit()

    def mouseDoubleClickEvent(self, e):
        i = self._hit(e.position())
        if i is not None and not self._is_end(i):
            self.pressed.emit()
            del self._pts[i]
            self.update()
            self.changed.emit([list(p) for p in self._pts])
            self.released.emit()


# ------------------------------------------------------------------ histogram
class HistogramWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(84)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._h: np.ndarray | None = None

    def set_histogram(self, h: np.ndarray | None) -> None:
        self._h = h
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(theme.INPUT_BG))
        p.setPen(QPen(QColor(theme.PANEL_EDGE), 1))
        for i in range(1, 4):
            x = self.width() * i / 4
            p.drawLine(QPointF(x, 0), QPointF(x, self.height()))
        if self._h is None:
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        n = self._h.shape[1]
        body = self._h[:, 1:-1]  # the end bins hold clipped pixels and would flatten everything else
        top = max(float(np.sqrt(body).max()), 1.0)
        w, h = self.width(), self.height() - 3
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        for c, col in enumerate((QColor(190, 40, 40), QColor(40, 170, 60), QColor(50, 90, 210))):
            poly = QPolygonF([QPointF(0, h)])
            for i in range(n):
                v = float(np.sqrt(self._h[c, i])) / top
                poly.append(QPointF(i / (n - 1) * w, h - min(v, 1.0) * (h - 4)))
            poly.append(QPointF(w, h))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawPolygon(poly)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        # clipping markers at the ends
        total = float(self._h[3].sum()) or 1.0
        if self._h[3, 0] / total > 0.002:
            p.fillRect(QRectF(0, 0, 4, self.height()), QColor(*theme.CLIP_LOW))
        if self._h[3, -1] / total > 0.002:
            p.fillRect(QRectF(self.width() - 4, 0, 4, self.height()), QColor(*theme.CLIP_HIGH))
