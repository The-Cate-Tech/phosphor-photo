# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The picture view: fit, zoom to 100%, pan.

The scene is measured in *full-resolution pixels* no matter how big the pixmap on show
is. A 2048 px preview is just drawn scaled up to the full-size frame, and when the
full-resolution render arrives it replaces it without the view jumping. So zoom 1.0 is a
true 1:1.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap, QTransform
from PySide6.QtWidgets import QGraphicsEllipseItem, QGraphicsPixmapItem, QGraphicsScene, QGraphicsView

from . import theme


class ImageView(QGraphicsView):
    zoomChanged = Signal(float)  # current scale in full-resolution pixels
    doubleClicked = Signal()
    measured = Signal(QRectF)  # the box drawn round something, in finished-picture pixels
    measureCancelled = Signal()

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
        self._measuring = False
        self._from: QPointF | None = None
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

    def start_measure(self) -> None:
        """The next drag draws an ellipse instead of panning, then `measured` is emitted once."""
        self._measuring, self._from = True, None
        self._ring.hide()
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.viewport().setCursor(Qt.CursorShape.CrossCursor)
        self.setFocus()

    def stop_measure(self) -> None:
        self._measuring, self._from = False, None
        self._ring.hide()
        self.viewport().unsetCursor()
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)

    def mousePressEvent(self, e):
        if self._measuring and e.button() == Qt.MouseButton.LeftButton:
            self._from = self.mapToScene(e.position().toPoint())
            self._ring.setRect(QRectF(self._from, self._from))
            self._ring.show()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._measuring:
            if self._from is not None:
                self._ring.setRect(QRectF(self._from, self.mapToScene(e.position().toPoint())).normalized())
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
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
        self.doubleClicked.emit()
