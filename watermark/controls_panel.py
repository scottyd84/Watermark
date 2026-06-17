"""Right-hand controls panel bound to a shared ``WatermarkConfig``.

Emits ``changed`` whenever any setting is edited so the main window can
re-render the preview.
"""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFontComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from watermark.config import ANCHORS, Mode, WatermarkConfig
from watermark.image_utils import INPUT_FILTER

# Layout order of the 3x3 anchor grid.
_ANCHOR_GRID = [
    ["top-left", "top-center", "top-right"],
    ["center-left", "center", "center-right"],
    ["bottom-left", "bottom-center", "bottom-right"],
]


class ControlsPanel(QWidget):
    changed = pyqtSignal()

    def __init__(self, config: WatermarkConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self._building = True
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)

        root.addWidget(self._build_mode_group())
        self._text_group = self._build_text_group()
        root.addWidget(self._text_group)
        self._image_group = self._build_image_group()
        root.addWidget(self._image_group)
        root.addWidget(self._build_appearance_group())
        root.addWidget(self._build_position_group())
        root.addWidget(self._build_tiling_group())
        root.addStretch(1)

        self._building = False
        self._sync_mode_visibility()

    # --- group builders ----------------------------------------------------
    def _build_mode_group(self) -> QGroupBox:
        box = QGroupBox("Watermark type")
        lay = QHBoxLayout(box)
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Text", Mode.TEXT)
        self.mode_combo.addItem("Image / logo", Mode.IMAGE)
        idx = self.mode_combo.findData(self.config.mode)
        self.mode_combo.setCurrentIndex(max(0, idx))
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        lay.addWidget(self.mode_combo)
        return box

    def _build_text_group(self) -> QGroupBox:
        box = QGroupBox("Text")
        form = QFormLayout(box)
        self.text_edit = QLineEdit(self.config.text)
        self.text_edit.textChanged.connect(self._on_text_changed)
        form.addRow("Text", self.text_edit)

        self.font_combo = QFontComboBox()
        if self.config.font_family:
            self.font_combo.setCurrentText(self.config.font_family)
        self.font_combo.currentFontChanged.connect(self._on_font_changed)
        form.addRow("Font", self.font_combo)

        self.color_btn = QPushButton()
        self._update_color_btn()
        self.color_btn.clicked.connect(self._pick_color)
        form.addRow("Color", self.color_btn)
        return box

    def _build_image_group(self) -> QGroupBox:
        box = QGroupBox("Logo image")
        lay = QHBoxLayout(box)
        self.logo_label = QLabel(self.config.logo_path or "No logo selected")
        self.logo_label.setWordWrap(True)
        btn = QPushButton("Choose…")
        btn.clicked.connect(self._pick_logo)
        lay.addWidget(self.logo_label, 1)
        lay.addWidget(btn)
        return box

    def _build_appearance_group(self) -> QGroupBox:
        box = QGroupBox("Appearance")
        form = QFormLayout(box)

        self.opacity_slider, opacity_row = self._slider(0, 100, self.config.opacity, "%")
        self.opacity_slider.valueChanged.connect(self._on_opacity)
        form.addRow("Opacity", opacity_row)

        self.scale_slider, scale_row = self._slider(1, 100, self.config.scale, "%")
        self.scale_slider.valueChanged.connect(self._on_scale)
        form.addRow("Size", scale_row)

        self.rotation_spin = QSpinBox()
        self.rotation_spin.setRange(-180, 180)
        self.rotation_spin.setSuffix("°")
        self.rotation_spin.setValue(self.config.rotation)
        self.rotation_spin.valueChanged.connect(self._on_rotation)
        form.addRow("Rotation", self.rotation_spin)
        return box

    def _build_position_group(self) -> QGroupBox:
        box = QGroupBox("Position")
        outer = QVBoxLayout(box)

        grid = QGridLayout()
        self.anchor_group = QButtonGroup(self)
        self.anchor_group.setExclusive(True)
        self._anchor_buttons: dict[str, QToolButton] = {}
        for r, row in enumerate(_ANCHOR_GRID):
            for c, name in enumerate(row):
                btn = QToolButton()
                btn.setCheckable(True)
                btn.setText("•")
                btn.setToolTip(name)
                btn.setFixedSize(34, 28)
                if name == self.config.anchor:
                    btn.setChecked(True)
                btn.clicked.connect(lambda _=False, n=name: self._on_anchor(n))
                self.anchor_group.addButton(btn)
                self._anchor_buttons[name] = btn
                grid.addWidget(btn, r, c)
        outer.addLayout(grid)
        outer.addWidget(QLabel("…or drag on the image to place freely"))

        margins = QFormLayout()
        self.margin_x_spin = QSpinBox()
        self.margin_x_spin.setRange(0, 500)
        self.margin_x_spin.setValue(self.config.margin_x)
        self.margin_x_spin.valueChanged.connect(self._on_margin_x)
        self.margin_y_spin = QSpinBox()
        self.margin_y_spin.setRange(0, 500)
        self.margin_y_spin.setValue(self.config.margin_y)
        self.margin_y_spin.valueChanged.connect(self._on_margin_y)
        margins.addRow("Margin X", self.margin_x_spin)
        margins.addRow("Margin Y", self.margin_y_spin)
        outer.addLayout(margins)
        return box

    def _build_tiling_group(self) -> QGroupBox:
        box = QGroupBox("Tiling")
        form = QFormLayout(box)
        self.tiled_check = QCheckBox("Repeat across image")
        self.tiled_check.setChecked(self.config.tiled)
        self.tiled_check.toggled.connect(self._on_tiled)
        form.addRow(self.tiled_check)

        self.spacing_spin = QSpinBox()
        self.spacing_spin.setRange(0, 1000)
        self.spacing_spin.setValue(self.config.tile_spacing)
        self.spacing_spin.valueChanged.connect(self._on_spacing)
        form.addRow("Spacing", self.spacing_spin)

        self.tile_angle_spin = QSpinBox()
        self.tile_angle_spin.setRange(-180, 180)
        self.tile_angle_spin.setSuffix("°")
        self.tile_angle_spin.setValue(self.config.tile_angle)
        self.tile_angle_spin.valueChanged.connect(self._on_tile_angle)
        form.addRow("Angle", self.tile_angle_spin)
        return box

    # --- helpers -----------------------------------------------------------
    def _slider(self, lo, hi, val, suffix):
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(lo, hi)
        slider.setValue(val)
        label = QLabel(f"{val}{suffix}")
        label.setMinimumWidth(38)
        slider.valueChanged.connect(lambda v: label.setText(f"{v}{suffix}"))
        lay.addWidget(slider, 1)
        lay.addWidget(label)
        return slider, row

    def _emit(self):
        if not self._building:
            self.changed.emit()

    def _update_color_btn(self):
        r, g, b = self.config.color
        self.color_btn.setStyleSheet(
            f"background-color: rgb({r},{g},{b}); min-height: 20px; border: 1px solid #888;"
        )
        self.color_btn.setText(f"#{r:02X}{g:02X}{b:02X}")

    def _sync_mode_visibility(self):
        is_text = self.config.mode == Mode.TEXT
        self._text_group.setVisible(is_text)
        self._image_group.setVisible(not is_text)

    # --- signal handlers ---------------------------------------------------
    def _on_mode_changed(self, _idx):
        self.config.mode = self.mode_combo.currentData()
        self._sync_mode_visibility()
        self._emit()

    def _on_text_changed(self, text):
        self.config.text = text
        self._emit()

    def _on_font_changed(self, font):
        self.config.font_family = font.family()
        self._emit()

    def _pick_color(self):
        initial = QColor(*self.config.color)
        color = QColorDialog.getColor(initial, self, "Watermark color")
        if color.isValid():
            self.config.color = (color.red(), color.green(), color.blue())
            self._update_color_btn()
            self._emit()

    def _pick_logo(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose logo image", "", INPUT_FILTER)
        if path:
            self.config.logo_path = path
            self.logo_label.setText(path)
            self._emit()

    def _on_opacity(self, v):
        self.config.opacity = v
        self._emit()

    def _on_scale(self, v):
        self.config.scale = v
        self._emit()

    def _on_rotation(self, v):
        self.config.rotation = v
        self._emit()

    def _on_anchor(self, name):
        self.config.anchor = name
        self.config.position = ANCHORS[name]
        self._emit()

    def _on_margin_x(self, v):
        self.config.margin_x = v
        self._emit()

    def _on_margin_y(self, v):
        self.config.margin_y = v
        self._emit()

    def _on_tiled(self, checked):
        self.config.tiled = checked
        self._emit()

    def _on_spacing(self, v):
        self.config.tile_spacing = v
        self._emit()

    def _on_tile_angle(self, v):
        self.config.tile_angle = v
        self._emit()

    # --- called by main window when the user drags on the preview ----------
    def set_free_position(self, nx: float, ny: float):
        self.config.anchor = None
        self.config.position = (nx, ny)
        checked = self.anchor_group.checkedButton()
        if checked is not None:
            self.anchor_group.setExclusive(False)
            checked.setChecked(False)
            self.anchor_group.setExclusive(True)
        self._emit()
