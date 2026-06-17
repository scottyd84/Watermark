"""Pure-Pillow watermark compositing.

This module has **no Qt dependency** so it can be unit tested headlessly and
reused verbatim by both the GUI preview and the batch exporter.
"""

from __future__ import annotations

import math
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from watermark.config import Mode, WatermarkConfig

# Common system font directories to search for a named family.
_FONT_DIRS = [
    "/usr/share/fonts",
    "/usr/local/share/fonts",
    "/Library/Fonts",
    "/System/Library/Fonts",
    "C:\\Windows\\Fonts",
]


@lru_cache(maxsize=64)
def _find_font_file(family: str) -> str | None:
    """Best-effort search for a .ttf/.otf whose filename matches *family*."""
    if not family:
        return None
    import os

    needle = family.lower().replace(" ", "")
    for root in _FONT_DIRS:
        if not os.path.isdir(root):
            continue
        for dirpath, _dirs, files in os.walk(root):
            for name in files:
                if not name.lower().endswith((".ttf", ".otf")):
                    continue
                stem = os.path.splitext(name)[0].lower().replace(" ", "")
                if needle in stem:
                    return os.path.join(dirpath, name)
    return None


def _load_font(cfg: WatermarkConfig) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = _find_font_file(cfg.font_family)
    if path:
        try:
            return ImageFont.truetype(path, cfg.font_size)
        except OSError:
            pass
    # Fall back to a scalable default so font_size is still honoured.
    try:
        return ImageFont.load_default(size=cfg.font_size)
    except TypeError:  # Pillow < 10.1 has no size arg
        return ImageFont.load_default()


def _apply_opacity(layer: Image.Image, opacity: int) -> Image.Image:
    """Scale the alpha channel of an RGBA *layer* by opacity (0-100)."""
    if opacity >= 100:
        return layer
    factor = max(0, min(100, opacity)) / 100.0
    r, g, b, a = layer.split()
    a = a.point(lambda v: int(v * factor))
    return Image.merge("RGBA", (r, g, b, a))


def _make_text_mark(cfg: WatermarkConfig) -> Image.Image:
    """Render the text watermark as a tightly-cropped RGBA image."""
    font = _load_font(cfg)
    text = cfg.text or " "
    # Measure with a scratch draw context.
    scratch = Image.new("RGBA", (1, 1))
    draw = ImageDraw.Draw(scratch)
    bbox = draw.multiline_textbbox((0, 0), text, font=font)
    w = max(1, bbox[2] - bbox[0])
    h = max(1, bbox[3] - bbox[1])
    pad = max(2, cfg.font_size // 8)
    mark = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(mark)
    d.multiline_text(
        (pad - bbox[0], pad - bbox[1]),
        text,
        font=font,
        fill=(*cfg.color, 255),
    )
    return mark


def _make_image_mark(cfg: WatermarkConfig, base_w: int) -> Image.Image:
    """Load and size the logo watermark relative to the base width."""
    logo = Image.open(cfg.logo_path).convert("RGBA")
    target_w = max(1, int(base_w * cfg.scale / 100.0))
    if logo.width != target_w:
        ratio = target_w / logo.width
        logo = logo.resize(
            (target_w, max(1, int(logo.height * ratio))),
            Image.Resampling.LANCZOS,
        )
    return logo


def _scale_text_mark(mark: Image.Image, cfg: WatermarkConfig, base_w: int) -> Image.Image:
    """Optionally scale a text mark to ``cfg.scale`` percent of base width."""
    target_w = max(1, int(base_w * cfg.scale / 100.0))
    if mark.width == target_w:
        return mark
    ratio = target_w / mark.width
    return mark.resize(
        (target_w, max(1, int(mark.height * ratio))),
        Image.Resampling.LANCZOS,
    )


def build_mark(cfg: WatermarkConfig, base_w: int) -> Image.Image:
    """Build the watermark image (pre-tiling), with opacity and rotation applied."""
    if cfg.mode == Mode.IMAGE:
        if not cfg.logo_path:
            return Image.new("RGBA", (1, 1), (0, 0, 0, 0))
        mark = _make_image_mark(cfg, base_w)
    else:
        mark = _make_text_mark(cfg)
        mark = _scale_text_mark(mark, cfg, base_w)

    mark = _apply_opacity(mark, cfg.opacity)

    if cfg.rotation % 360 != 0:
        mark = mark.rotate(cfg.rotation, expand=True, resample=Image.Resampling.BICUBIC)
    return mark


def _tiled_layer(mark: Image.Image, size: tuple[int, int], cfg: WatermarkConfig) -> Image.Image:
    """Paste *mark* repeatedly across a layer of *size*, rotated by tile_angle."""
    bw, bh = size
    # Render onto an oversized canvas so rotation doesn't leave empty corners.
    diag = int(math.hypot(bw, bh)) + max(mark.size)
    big = Image.new("RGBA", (diag, diag), (0, 0, 0, 0))
    step_x = mark.width + max(0, cfg.tile_spacing)
    step_y = mark.height + max(0, cfg.tile_spacing)
    y = 0
    row = 0
    while y < diag:
        # Stagger alternate rows for a nicer repeat pattern.
        offset = (step_x // 2) if row % 2 else 0
        x = -offset
        while x < diag:
            big.alpha_composite(mark, (x, y))
            x += step_x
        y += step_y
        row += 1

    if cfg.tile_angle % 360 != 0:
        big = big.rotate(cfg.tile_angle, expand=False, resample=Image.Resampling.BICUBIC)

    # Center-crop the oversized canvas back to the base size.
    left = (big.width - bw) // 2
    top = (big.height - bh) // 2
    return big.crop((left, top, left + bw, top + bh))


def _single_position(mark: Image.Image, size: tuple[int, int], cfg: WatermarkConfig) -> tuple[int, int]:
    """Top-left paste coordinate for a single (non-tiled) watermark."""
    bw, bh = size
    nx, ny = cfg.resolved_position()
    # The normalized point indicates where the *same* normalized point of the
    # mark should land, so the mark stays fully on-canvas at the corners.
    x = nx * bw - nx * mark.width
    y = ny * bh - ny * mark.height
    # Apply edge margins only when snapped to a preset anchor.
    if cfg.anchor is not None:
        x += cfg.margin_x * (1 - 2 * nx)
        y += cfg.margin_y * (1 - 2 * ny)
    return int(round(x)), int(round(y))


def render(base: Image.Image, cfg: WatermarkConfig) -> Image.Image:
    """Composite the watermark described by *cfg* onto *base*. Returns RGBA."""
    base = base.convert("RGBA")
    mark = build_mark(cfg, base.width)
    if mark.size == (1, 1):  # nothing to draw (e.g. no logo chosen)
        return base

    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    if cfg.tiled:
        layer = _tiled_layer(mark, base.size, cfg)
    else:
        layer.alpha_composite(mark, _single_position(mark, base.size, cfg))

    return Image.alpha_composite(base, layer)


def export(base: Image.Image, cfg: WatermarkConfig, path: str) -> None:
    """Render and save to *path*, flattening to RGB for formats without alpha."""
    result = render(base, cfg)
    ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
    if ext in {"jpg", "jpeg", "bmp"}:
        background = Image.new("RGB", result.size, (255, 255, 255))
        background.paste(result, mask=result.split()[3])
        background.save(path)
    else:
        result.save(path)
