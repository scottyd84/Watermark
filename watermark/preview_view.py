"""Interactive preview: shows the composited image and lets you drag to place
the watermark.

The view displays the full composite (rendered by the engine) as a pixmap.
Pressing/dragging on the image reports a normalized (x, y) position so the
main window can move the watermark and re-render — giving live drag placement.
"""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QGraphicsPixmapItem, QGraphicsScene, QGraphicsView


class PreviewView(QGraphicsView):
    # Emits normalized (x, y) in [0, 1] of the position dragged to.
    positionChanged = pyqtSignal(float, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._item = QGraphicsPixmapItem()
        self._scene.addItem(self._item)
        self.setRenderHints(self.renderHints())
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(480, 360)
        self._has_image = False

    def set_pixmap(self, pixmap: QPixmap) -> None:
        first = not self._has_image or self._item.pixmap().size() != pixmap.size()
        self._item.setPixmap(pixmap)
        self._scene.setSceneRect(self._item.boundingRect())
        self._has_image = True
        if first:
            self._fit()

    def clear(self) -> None:
        self._item.setPixmap(QPixmap())
        self._has_image = False

    def _fit(self) -> None:
        if self._has_image:
            self.fitInView(self._item, Qt.AspectRatioMode.KeepAspectRatio)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    # --- drag-to-place -----------------------------------------------------
    def _emit_for_event(self, event) -> None:
        if not self._has_image:
            return
        scene_pt = self.mapToScene(event.position().toPoint())
        rect = self._item.boundingRect()
        if rect.width() <= 0 or rect.height() <= 0:
            return
        nx = min(1.0, max(0.0, scene_pt.x() / rect.width()))
        ny = min(1.0, max(0.0, scene_pt.y() / rect.height()))
        self.positionChanged.emit(nx, ny)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._emit_for_event(event)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._emit_for_event(event)
        super().mouseMoveEvent(event)
