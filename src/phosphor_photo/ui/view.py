# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The picture view: fit, zoom to 100%, pan.

The scene is measured in *full-resolution pixels* no matter how big the pixmap on show
is. A 2048 px preview is just drawn scaled up to the full-size frame, and when the
full-resolution render arrives it replaces it without the view jumping. So zoom 1.0 is a
true 1:1.
"""

from __future__ import annotations

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPixmap, QTransform
from PySide6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsLineItem,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGraphicsView,
)

from ..core import crop as cropmath
from . import theme


class ImageView(QGraphicsView):
    zoomChanged = Signal(float)  # current scale in full-resolution pixels
    doubleClicked = Signal()
    measured = Signal(QRectF)  # the box drawn round something, in finished-picture pixels
    lineDrawn = Signal(QPointF, QPointF)  # from, to
    measureCancelled = Signal()
    cropBegin = Signal()  # the frame is about to be dragged
    cropChanged = Signal(tuple)  # x, y, w, h in pixels of the picture on show
    cropEnd = Signal()
    cropAccepted = Signal()
    cropCancelled = Signal()

    MIN_ZOOM, MAX_ZOOM = 0.02, 8.0

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._item = QGraphicsPixmapItem()
        self._item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self._scene.addItem(self._item)
        self._ring = QGraphicsEllipseItem()
        pen = QPen(QColor(theme.ACCENT), 2)
        pen.setCosmetic(True)  # the same thickness at any zoom
        self._ring.setPen(pen)
        self._ring.setZValue(10)
        self._ring.hide()
        self._scene.addItem(self._ring)
        self._line = QGraphicsLineItem()
        self._line.setPen(pen)
        self._line.setZValue(10)
        self._line.hide()
        self._scene.addItem(self._line)
        self._measuring = False
        self._drawing_line = False
        self._from: QPointF | None = None
        self._crop: tuple | None = None  # the crop frame, while cropping
        self._crop_aspect: float | None = None
        self._crop_grab: tuple | None = None  # handle, where it was grabbed, frame then
        self._fit = True
        self._logical = (1, 1)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setRenderHints(QPainter.RenderHint.SmoothPixmapTransform)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)

    # ---- content
    def set_image(self, img: QImage, logical_size: tuple[int, int]) -> None:
        """Show img, drawn as if it were logical_size pixels (the full-resolution frame)."""
        lw, lh = logical_size
        self._logical = (lw, lh)
        self._item.setPixmap(QPixmap.fromImage(img))
        # both ways separately: while a slider is dragged the picture may be one step behind
        self._item.setTransform(QTransform.fromScale(lw / max(img.width(), 1), lh / max(img.height(), 1)))
        self._scene.setSceneRect(0, 0, lw, lh)
        if self._fit:
            self.fit()

    def clear(self) -> None:
        self._item.setPixmap(QPixmap())

    def has_image(self) -> bool:
        return not self._item.pixmap().isNull()

    # ---- zoom
    def zoom(self) -> float:
        return self.transform().m11()

    def fit_zoom(self) -> float:
        lw, lh = self._logical
        vw, vh = max(self.viewport().width(), 1), max(self.viewport().height(), 1)
        return min(vw / lw, vh / lh)

    def is_fit(self) -> bool:
        return self._fit

    def fit(self) -> None:
        self._fit = True
        self.resetTransform()
        z = self.fit_zoom()
        self.scale(z, z)
        self.centerOn(self._logical[0] / 2, self._logical[1] / 2)
        self.zoomChanged.emit(self.zoom())

    def set_zoom(self, z: float, center: QPointF | None = None) -> None:
        z = min(max(z, self.MIN_ZOOM), self.MAX_ZOOM)
        self._fit = False
        old = self.transformationAnchor()
        if center is not None:
            self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.resetTransform()
        self.scale(z, z)
        if center is not None:
            self.centerOn(center)
        self.setTransformationAnchor(old)
        self.zoomChanged.emit(self.zoom())

    def one_to_one(self) -> None:
        self.set_zoom(1.0, self.mapToScene(self.viewport().rect().center()))

    def toggle_fit_100(self) -> None:
        if self._fit or self.zoom() < 0.999:
            self.one_to_one()
        else:
            self.fit()

    # ---- measuring
    def is_measuring(self) -> bool:
        return self._measuring

    def start_measure(self, line: bool = False) -> None:
        """The next drag draws an ellipse (or a line) instead of panning, then `measured` (or
        `lineDrawn`) is emitted once."""
        self._measuring, self._from, self._drawing_line = True, None, line
        self._line.hide()
        self._ring.hide()
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.viewport().setCursor(Qt.CursorShape.CrossCursor)
        self.setFocus()

    def stop_measure(self) -> None:
        self._measuring, self._from = False, None
        self._ring.hide()
        self._line.hide()
        self.viewport().unsetCursor()
        if self._crop is None:
            self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)

    # ---- cropping
    HANDLE = 14  # how near, in screen pixels, counts as on a handle or edge

    def is_cropping(self) -> bool:
        return self._crop is not None

    def set_crop(self, frame: tuple, aspect: float | None) -> None:
        """Show the crop frame (starting crop mode if needed)."""
        if self._crop is None:
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.setMouseTracking(True)
            self.viewport().setMouseTracking(True)
        self._crop, self._crop_aspect = tuple(frame), aspect
        self.viewport().update()

    def end_crop(self) -> None:
        self._crop = self._crop_grab = None
        self.viewport().unsetCursor()
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.viewport().update()

    def _crop_handle(self, p: QPointF) -> str:
        """What's under scene point p: "n", "se"..., "move", or "" outside the frame."""
        x, y, w, h = self._crop
        r = self.HANDLE / max(self.zoom(), 1e-6)
        if not (x - r <= p.x() <= x + w + r and y - r <= p.y() <= y + h + r):
            return ""
        rx, ry = min(r, w / 3), min(r, h / 3)  # leave room to grab the middle of a tiny frame
        v = "n" if p.y() < y + ry else "s" if p.y() > y + h - ry else ""
        o = "w" if p.x() < x + rx else "e" if p.x() > x + w - rx else ""
        return v + o or "move"

    def _crop_cursor(self, handle: str) -> None:
        S = Qt.CursorShape
        shapes = {"n": S.SizeVerCursor, "s": S.SizeVerCursor, "e": S.SizeHorCursor, "w": S.SizeHorCursor,
                  "nw": S.SizeFDiagCursor, "se": S.SizeFDiagCursor, "ne": S.SizeBDiagCursor, "sw": S.SizeBDiagCursor,
                  "move": S.SizeAllCursor}  # fmt: skip
        self.viewport().setCursor(shapes.get(handle, S.ArrowCursor))

    def drawForeground(self, painter: QPainter, rect: QRectF) -> None:
        if self._crop is None:
            return
        x, y, w, h = self._crop
        frame, z = QRectF(x, y, w, h), max(self.zoom(), 1e-6)
        outside = QPainterPath()
        outside.setFillRule(Qt.FillRule.OddEvenFill)
        outside.addRect(QRectF(0, 0, *self._logical))
        outside.addRect(frame)
        painter.fillPath(outside, QColor(0, 0, 0, 150))
        thin = QPen(QColor(255, 255, 255, 90), 1)
        thin.setCosmetic(True)
        painter.setPen(thin)
        for i in (1, 2):
            painter.drawLine(QPointF(x + w * i / 3, y), QPointF(x + w * i / 3, y + h))
            painter.drawLine(QPointF(x, y + h * i / 3), QPointF(x + w, y + h * i / 3))
        edge = QPen(QColor(theme.ACCENT), 1.5)
        edge.setCosmetic(True)
        painter.setPen(edge)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(frame)
        s = 8 / z
        painter.setBrush(QColor(theme.ACCENT))
        for px in (x, x + w / 2, x + w):
            for py in (y, y + h / 2, y + h):
                if (px, py) != (x + w / 2, y + h / 2):
                    painter.drawRect(QRectF(px - s / 2, py - s / 2, s, s))

    def mousePressEvent(self, e):
        if self._crop is not None and not self._measuring and e.button() == Qt.MouseButton.LeftButton:
            p = self.mapToScene(e.position().toPoint())
            handle = self._crop_handle(p)
            if handle:
                self._crop_grab = (handle, p, self._crop)
                self.cropBegin.emit()
            return
        if self._measuring and e.button() == Qt.MouseButton.LeftButton:
            self._from = self.mapToScene(e.position().toPoint())
            if self._drawing_line:
                self._line.setLine(QLineF(self._from, self._from))
                self._line.show()
                return
            self._ring.setRect(QRectF(self._from, self._from))
            self._ring.show()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._crop is not None and not self._measuring:
            p = self.mapToScene(e.position().toPoint())
            if self._crop_grab is None:
                self._crop_cursor(self._crop_handle(p))
                return
            handle, start, frame = self._crop_grab
            W, H = self._logical
            d = p - start
            if handle == "move":
                new = cropmath.move(frame, d.x(), d.y(), W, H)
            else:
                # follow the hand from where it grabbed, so the edge doesn't jump to the cursor
                gx = frame[0] if "w" in handle else frame[0] + frame[2]
                gy = frame[1] if "n" in handle else frame[1] + frame[3]
                new = cropmath.resize(frame, handle, gx + d.x(), gy + d.y(), W, H, self._crop_aspect, max(W, H) / 50)
            self._crop = new
            self.viewport().update()
            self.cropChanged.emit(new)
            return
        if self._measuring and self._drawing_line:
            if self._from is not None:
                self._line.setLine(QLineF(self._from, self.mapToScene(e.position().toPoint())))
            return
        if self._measuring:
            if self._from is not None:
                self._ring.setRect(QRectF(self._from, self.mapToScene(e.position().toPoint())).normalized())
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._crop_grab is not None and e.button() == Qt.MouseButton.LeftButton:
            self._crop_grab = None
            self.cropEnd.emit()
            return
        if self._measuring and self._drawing_line and self._from is not None and e.button() == Qt.MouseButton.LeftButton:
            a, b, self._from = self._from, self.mapToScene(e.position().toPoint()), None
            if QLineF(a, b).length() * self.zoom() < 24:
                self._line.hide()
                return
            self.stop_measure()
            self.lineDrawn.emit(a, b)
            return
        if self._measuring and e.button() == Qt.MouseButton.LeftButton and self._from is not None:
            r = QRectF(self._from, self.mapToScene(e.position().toPoint())).normalized()
            z = self.zoom()
            self._from = None
            if min(r.width(), r.height()) * z < 12:  # a click or a twitch: let them try again
                self._ring.hide()
                return
            self.stop_measure()
            self.measured.emit(r)
            return
        super().mouseReleaseEvent(e)

    def keyPressEvent(self, e):
        if self._measuring and e.key() == Qt.Key.Key_Escape:
            self.stop_measure()
            self.measureCancelled.emit()
            return
        if self._crop is not None and e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.cropAccepted.emit()
            return
        if self._crop is not None and e.key() == Qt.Key.Key_Escape:
            self.cropCancelled.emit()
            return
        super().keyPressEvent(e)

    # ---- events
    def wheelEvent(self, e):
        if not self.has_image():
            return
        step = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        z = self.zoom()
        nz = min(max(z * step, self.MIN_ZOOM), self.MAX_ZOOM)
        if abs(nz - z) < 1e-9:
            return
        self._fit = False
        self.scale(nz / z, nz / z)  # AnchorUnderMouse keeps the point under the cursor fixed
        self.zoomChanged.emit(self.zoom())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self._fit and self.has_image():
            self.fit()

    def mouseDoubleClickEvent(self, e):
        if self._measuring:
            return
        if self._crop is not None:
            self.cropAccepted.emit()
            return
        self.doubleClicked.emit()
