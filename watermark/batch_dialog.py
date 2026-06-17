"""Batch watermarking: apply the current settings to many images at once.

The work runs in a ``QThread`` worker so the UI stays responsive, reporting
progress back to a dialog.
"""

from __future__ import annotations

import os

from PIL import Image
from PyQt6.QtCore import QObject, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)

from watermark import engine
from watermark.config import WatermarkConfig
from watermark.image_utils import INPUT_EXTENSIONS, INPUT_FILTER

_OUTPUT_FORMATS = {
    "PNG (.png)": "png",
    "JPEG (.jpg)": "jpg",
    "WebP (.webp)": "webp",
}


class _Worker(QObject):
    progress = pyqtSignal(int, str)  # index (1-based), message
    finished = pyqtSignal(int, int)  # ok_count, fail_count

    def __init__(self, files, out_dir, suffix, ext, config: WatermarkConfig):
        super().__init__()
        self._files = files
        self._out_dir = out_dir
        self._suffix = suffix
        self._ext = ext
        # Snapshot the config so later UI edits can't change an in-flight run.
        self._config = config.copy()
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        ok = fail = 0
        for i, path in enumerate(self._files, start=1):
            if self._cancel:
                break
            name = os.path.basename(path)
            try:
                with Image.open(path) as img:
                    img.load()
                    stem = os.path.splitext(name)[0]
                    out_path = os.path.join(self._out_dir, f"{stem}{self._suffix}.{self._ext}")
                    engine.export(img, self._config, out_path)
                ok += 1
                self.progress.emit(i, f"Saved {name}")
            except Exception as exc:  # noqa: BLE001
                fail += 1
                self.progress.emit(i, f"Failed {name}: {exc}")
        self.finished.emit(ok, fail)


class BatchDialog(QDialog):
    def __init__(self, config: WatermarkConfig, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Batch Process")
        self.resize(560, 480)
        self._config = config
        self._out_dir = ""
        self._thread: QThread | None = None
        self._worker: _Worker | None = None

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Uses the watermark settings currently in the main window."))

        # File list + add/remove buttons.
        self.file_list = QListWidget()
        layout.addWidget(self.file_list, 1)
        file_btns = QHBoxLayout()
        add_files = QPushButton("Add Files…")
        add_files.clicked.connect(self._add_files)
        add_folder = QPushButton("Add Folder…")
        add_folder.clicked.connect(self._add_folder)
        clear = QPushButton("Clear")
        clear.clicked.connect(self.file_list.clear)
        file_btns.addWidget(add_files)
        file_btns.addWidget(add_folder)
        file_btns.addWidget(clear)
        file_btns.addStretch(1)
        layout.addLayout(file_btns)

        # Output directory.
        out_row = QHBoxLayout()
        self.out_label = QLabel("Output folder: (none)")
        out_btn = QPushButton("Choose…")
        out_btn.clicked.connect(self._choose_output)
        out_row.addWidget(self.out_label, 1)
        out_row.addWidget(out_btn)
        layout.addLayout(out_row)

        # Suffix + format.
        opts = QHBoxLayout()
        opts.addWidget(QLabel("Suffix"))
        self.suffix_edit = QLineEdit("_wm")
        opts.addWidget(self.suffix_edit)
        opts.addWidget(QLabel("Format"))
        self.format_combo = QComboBox()
        self.format_combo.addItems(_OUTPUT_FORMATS.keys())
        opts.addWidget(self.format_combo)
        layout.addLayout(opts)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.progress)
        self.status = QLabel("")
        layout.addWidget(self.status)

        # Action buttons.
        actions = QHBoxLayout()
        actions.addStretch(1)
        self.run_btn = QPushButton("Run")
        self.run_btn.clicked.connect(self._run)
        self.close_btn = QPushButton("Close")
        self.close_btn.clicked.connect(self.reject)
        actions.addWidget(self.run_btn)
        actions.addWidget(self.close_btn)
        layout.addLayout(actions)

    # --- input collection --------------------------------------------------
    def _existing_paths(self) -> set[str]:
        return {self.file_list.item(i).text() for i in range(self.file_list.count())}

    def _add_paths(self, paths):
        existing = self._existing_paths()
        for p in paths:
            if p not in existing:
                self.file_list.addItem(p)
                existing.add(p)

    def _add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Add images", "", INPUT_FILTER)
        self._add_paths(paths)

    def _add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Add folder of images")
        if not folder:
            return
        found = []
        for name in sorted(os.listdir(folder)):
            if name.lower().endswith(tuple(f".{e}" for e in INPUT_EXTENSIONS)):
                found.append(os.path.join(folder, name))
        self._add_paths(found)

    def _choose_output(self):
        folder = QFileDialog.getExistingDirectory(self, "Choose output folder")
        if folder:
            self._out_dir = folder
            self.out_label.setText(f"Output folder: {folder}")

    # --- run ---------------------------------------------------------------
    def _files(self) -> list[str]:
        return [self.file_list.item(i).text() for i in range(self.file_list.count())]

    def _run(self):
        files = self._files()
        if not files:
            self.status.setText("Add at least one image.")
            return
        if not self._out_dir:
            self.status.setText("Choose an output folder.")
            return
        ext = _OUTPUT_FORMATS[self.format_combo.currentText()]
        suffix = self.suffix_edit.text()

        self.progress.setVisible(True)
        self.progress.setRange(0, len(files))
        self.progress.setValue(0)
        self.run_btn.setEnabled(False)

        self._thread = QThread()
        self._worker = _Worker(files, self._out_dir, suffix, ext, self._config)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_finished)
        self._thread.start()

    def _on_progress(self, index: int, message: str):
        self.progress.setValue(index)
        self.status.setText(message)

    def _on_finished(self, ok: int, fail: int):
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait()
            self._thread = None
            self._worker = None
        self.run_btn.setEnabled(True)
        self.status.setText(f"Done — {ok} saved, {fail} failed.")

    def closeEvent(self, event):
        if self._worker is not None:
            self._worker.cancel()
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait()
        super().closeEvent(event)
