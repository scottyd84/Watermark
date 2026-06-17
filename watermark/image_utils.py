"""Helpers for moving images between Pillow and Qt, plus file dialog filters."""

from __future__ import annotations

from PIL import Image
from PyQt6.QtGui import QImage, QPixmap

# Formats we accept for input images and logos.
INPUT_EXTENSIONS = ("png", "jpg", "jpeg", "bmp", "tiff", "tif", "webp")
INPUT_FILTER = (
    "Images (" + " ".join(f"*.{e}" for e in INPUT_EXTENSIONS) + ");;All files (*)"
)
# Output formats offered when saving.
OUTPUT_FILTER = "PNG (*.png);;JPEG (*.jpg);;WebP (*.webp);;BMP (*.bmp);;TIFF (*.tiff)"


def pil_to_qpixmap(image: Image.Image) -> QPixmap:
    """Convert a Pillow image to a QPixmap (always via RGBA)."""
    rgba = image.convert("RGBA")
    data = rgba.tobytes("raw", "RGBA")
    qimg = QImage(data, rgba.width, rgba.height, QImage.Format.Format_RGBA8888)
    # copy() detaches the QImage from the temporary Python buffer.
    return QPixmap.fromImage(qimg.copy())


def qimage_to_pil(qimg: QImage) -> Image.Image:
    """Convert a QImage to a Pillow RGBA image."""
    qimg = qimg.convertToFormat(QImage.Format.Format_RGBA8888)
    width, height = qimg.width(), qimg.height()
    ptr = qimg.bits()
    ptr.setsize(height * width * 4)
    return Image.frombytes("RGBA", (width, height), bytes(ptr))
