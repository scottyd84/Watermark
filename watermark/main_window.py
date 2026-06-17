"""Main application window: preview + controls, menus, open/save, batch."""

from __future__ import annotations

import os

from PIL import Image
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QSplitter,
    QWidget,
)

from watermark import engine
from watermark.batch_dialog import BatchDialog
from watermark.config import WatermarkConfig
from watermark.controls_panel import ControlsPanel
from watermark.image_utils import INPUT_FILTER, OUTPUT_FILTER, pil_to_qpixmap
from watermark.preview_view import PreviewView

# Cap the preview render size for responsiveness; export always uses full res.
_PREVIEW_MAX = 1400


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Watermark")
        self.resize(1100, 720)

        self.config = WatermarkConfig()
        self._base: Image.Image | None = None  # full-resolution source
        self._preview_base: Image.Image | None = None  # downscaled for preview

        self.preview = PreviewView()
        self.preview.positionChanged.connect(self._on_preview_drag)

        self.controls = ControlsPanel(self.config)
        self.controls.changed.connect(self._schedule_render)

        controls_scroll = QScrollArea()
        controls_scroll.setWidgetResizable(True)
        controls_scroll.setWidget(self.controls)
        controls_scroll.setMinimumWidth(300)
        controls_scroll.setMaximumWidth(420)

        splitter = QSplitter()
        splitter.addWidget(self.preview)
        splitter.addWidget(controls_scroll)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        self.setCentralWidget(splitter)

        # Debounce timer so dragging sliders doesn't re-render on every tick.
        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.setInterval(40)
        self._render_timer.timeout.connect(self._render_preview)

        self._build_menu()
        self._update_actions_enabled()
        self.statusBar().showMessage("Open an image to begin (File ▸ Open).")

    # --- menu --------------------------------------------------------------
    def _build_menu(self):
        file_menu = self.menuBar().addMenu("&File")

        self.act_open = QAction("&Open Image…", self)
        self.act_open.setShortcut("Ctrl+O")
        self.act_open.triggered.connect(self.open_image)
        file_menu.addAction(self.act_open)

        self.act_save = QAction("&Save As…", self)
        self.act_save.setShortcut("Ctrl+S")
        self.act_save.triggered.connect(self.save_image)
        file_menu.addAction(self.act_save)

        file_menu.addSeparator()
        self.act_batch = QAction("&Batch Process…", self)
        self.act_batch.setShortcut("Ctrl+B")
        self.act_batch.triggered.connect(self.open_batch)
        file_menu.addAction(self.act_batch)

        file_menu.addSeparator()
        act_quit = QAction("&Quit", self)
        act_quit.setShortcut("Ctrl+Q")
        act_quit.triggered.connect(self.close)
        file_menu.addAction(act_quit)

    def _update_actions_enabled(self):
        has = self._base is not None
        self.act_save.setEnabled(has)

    # --- image loading / preview ------------------------------------------
    def open_image(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open image", "", INPUT_FILTER)
        if not path:
            return
        try:
            img = Image.open(path)
            img.load()
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Open failed", f"Could not open image:\n{exc}")
            return
        self._base = img.convert("RGBA")
        self._preview_base = self._make_preview_base(self._base)
        self._update_actions_enabled()
        self.statusBar().showMessage(f"{os.path.basename(path)} — {img.width}×{img.height}")
        self._render_preview()

    @staticmethod
    def _make_preview_base(base: Image.Image) -> Image.Image:
        if max(base.size) <= _PREVIEW_MAX:
            return base
        ratio = _PREVIEW_MAX / max(base.size)
        new_size = (int(base.width * ratio), int(base.height * ratio))
        return base.resize(new_size, Image.Resampling.LANCZOS)

    def _schedule_render(self):
        if self._base is not None:
            self._render_timer.start()

    def _render_preview(self):
        if self._preview_base is None:
            return
        try:
            result = engine.render(self._preview_base, self.config)
        except Exception as exc:  # noqa: BLE001 - surface any render error gracefully
            self.statusBar().showMessage(f"Preview error: {exc}")
            return
        self.preview.set_pixmap(pil_to_qpixmap(result))

    def _on_preview_drag(self, nx: float, ny: float):
        self.controls.set_free_position(nx, ny)

    # --- saving ------------------------------------------------------------
    def save_image(self):
        if self._base is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save watermarked image", "", OUTPUT_FILTER)
        if not path:
            return
        try:
            engine.export(self._base, self.config, path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Save failed", f"Could not save image:\n{exc}")
            return
        self.statusBar().showMessage(f"Saved {os.path.basename(path)}")

    # --- batch -------------------------------------------------------------
    def open_batch(self):
        dlg = BatchDialog(self.config, self)
        dlg.exec()
