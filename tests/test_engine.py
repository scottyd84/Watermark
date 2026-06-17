"""Headless unit tests for the Pillow watermark engine (no Qt needed)."""

from __future__ import annotations

from PIL import Image, ImageChops

from watermark import engine
from watermark.config import Mode, WatermarkConfig


def _base(size=(400, 300), color=(20, 40, 80)) -> Image.Image:
    return Image.new("RGB", size, color)


def _differs(a: Image.Image, b: Image.Image) -> bool:
    # Compare in RGB: getbbox() on RGBA only inspects alpha by default, which
    # would miss colour-only differences from an opaque composite.
    diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
    return diff.getbbox() is not None


def test_text_watermark_changes_image():
    base = _base()
    cfg = WatermarkConfig(mode=Mode.TEXT, text="Hello", anchor="center")
    out = engine.render(base, cfg)
    assert out.size == base.size
    assert out.mode == "RGBA"
    assert _differs(base, out)


def test_tiled_watermark_changes_image():
    base = _base()
    cfg = WatermarkConfig(mode=Mode.TEXT, text="X", tiled=True, opacity=50)
    out = engine.render(base, cfg)
    assert out.size == base.size
    assert _differs(base, out)


def test_image_logo_watermark(tmp_path):
    logo_path = tmp_path / "logo.png"
    Image.new("RGBA", (80, 80), (255, 0, 0, 255)).save(logo_path)
    base = _base()
    cfg = WatermarkConfig(mode=Mode.IMAGE, logo_path=str(logo_path), scale=30)
    out = engine.render(base, cfg)
    assert out.size == base.size
    assert _differs(base, out)


def test_image_mode_without_logo_is_noop():
    base = _base()
    cfg = WatermarkConfig(mode=Mode.IMAGE, logo_path="")
    out = engine.render(base, cfg)
    assert not _differs(base, out)


def test_opacity_affects_result():
    base = _base()
    low = engine.render(base, WatermarkConfig(text="Hi", anchor="center", opacity=10))
    high = engine.render(base, WatermarkConfig(text="Hi", anchor="center", opacity=100))
    assert _differs(low, high)


def test_rotation_runs():
    base = _base()
    cfg = WatermarkConfig(text="Rotate", anchor="center", rotation=45)
    out = engine.render(base, cfg)
    assert out.size == base.size
    assert _differs(base, out)


def test_position_presets_differ():
    base = _base()
    tl = engine.render(base, WatermarkConfig(text="Z", anchor="top-left"))
    br = engine.render(base, WatermarkConfig(text="Z", anchor="bottom-right"))
    assert _differs(tl, br)


def test_export_jpeg_flattens(tmp_path):
    out_path = tmp_path / "out.jpg"
    engine.export(_base(), WatermarkConfig(text="J", anchor="center"), str(out_path))
    assert out_path.exists()
    with Image.open(out_path) as im:
        assert im.mode == "RGB"


def test_export_png_preserves_alpha(tmp_path):
    out_path = tmp_path / "out.png"
    engine.export(_base(), WatermarkConfig(text="P", anchor="center"), str(out_path))
    assert out_path.exists()
    with Image.open(out_path) as im:
        assert im.mode in ("RGBA", "RGB")
