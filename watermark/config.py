"""Shared watermark configuration.

``WatermarkConfig`` is the single source of truth used by both the live GUI
preview and the batch exporter so they render identically.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum


class Mode(str, Enum):
    TEXT = "text"
    IMAGE = "image"


# The nine preset anchor positions. Values are normalized (x, y) in [0, 1]
# describing where on the base image the watermark's own anchor point sits.
ANCHORS: dict[str, tuple[float, float]] = {
    "top-left": (0.0, 0.0),
    "top-center": (0.5, 0.0),
    "top-right": (1.0, 0.0),
    "center-left": (0.0, 0.5),
    "center": (0.5, 0.5),
    "center-right": (1.0, 0.5),
    "bottom-left": (0.0, 1.0),
    "bottom-center": (0.5, 1.0),
    "bottom-right": (1.0, 1.0),
}


@dataclass
class WatermarkConfig:
    """Everything needed to render a watermark onto a base image."""

    mode: Mode = Mode.TEXT

    # --- Text watermark ---
    text: str = "© Watermark"
    font_family: str = ""  # empty -> Pillow default font
    font_size: int = 48
    color: tuple[int, int, int] = (255, 255, 255)
    bold: bool = False
    italic: bool = False

    # --- Image / logo watermark ---
    logo_path: str = ""

    # --- Common appearance ---
    opacity: int = 70  # 0-100
    scale: int = 25  # percent of base image width
    rotation: int = 0  # degrees, counter-clockwise

    # --- Positioning ---
    # If ``anchor`` is set, it wins and ``position`` is derived from it.
    # Dragging in the preview sets ``position`` directly and clears ``anchor``.
    anchor: str | None = "bottom-right"
    position: tuple[float, float] = (1.0, 1.0)  # normalized (x, y) in [0, 1]
    margin_x: int = 24  # pixels inset from edges (applies to preset anchors)
    margin_y: int = 24

    # --- Tiling / repeat ---
    tiled: bool = False
    tile_spacing: int = 60  # extra px gap between tiles
    tile_angle: int = 30  # degrees for the whole tiled layer

    def resolved_position(self) -> tuple[float, float]:
        """Return the normalized (x, y) anchor point in [0, 1]."""
        if self.anchor is not None and self.anchor in ANCHORS:
            return ANCHORS[self.anchor]
        return self.position

    def copy(self, **changes) -> "WatermarkConfig":
        return replace(self, **changes)
