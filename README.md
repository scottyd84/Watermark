# Watermark

A desktop app for adding watermarks to images. Upload an image, design a
**text**, **logo**, or **tiled/repeated** watermark with a live preview, then
save a single image or batch-process a whole folder.

Built with **Python + PyQt6** for the UI and **Pillow** for image compositing.

## Features

- **Three watermark types:** custom text (font, size, colour), an image/logo
  (PNG with transparency), or a tiled/repeated pattern across the whole image.
- **Live preview:** see changes instantly as you adjust settings.
- **Flexible placement:** drag the watermark anywhere on the image, or snap to
  one of nine preset positions (corners / edges / centre) with margin controls.
- **Adjustable appearance:** opacity, size (relative to the image), and rotation.
- **Single & batch:** export one image, or apply the same settings to many
  images at once with a progress indicator (runs off the UI thread).

## Requirements

- [`uv`](https://docs.astral.sh/uv/) (handles Python, the virtualenv, and deps)
- A desktop session (the GUI needs a display; Linux/macOS/Windows).

## Running

```sh
./run.sh
```

This runs `uv run python -m watermark`, which creates a `.venv` and installs
PyQt6 + Pillow on first launch. You can also run it directly:

```sh
uv run python -m watermark
```

## Usage

1. **File ▸ Open Image** (Ctrl+O) to load an image.
2. Pick a watermark type in the right-hand panel:
   - **Text** — type your text, choose font and colour.
   - **Image / logo** — click **Choose…** to select a PNG logo.
3. Adjust **opacity**, **size**, and **rotation**.
4. **Position** it: click a preset in the 3×3 grid (with margins), or just
   drag on the preview to place it freely.
5. Enable **Tiling ▸ Repeat across image** for a repeated anti-theft pattern,
   with spacing and angle controls.
6. **File ▸ Save As** (Ctrl+S) to export. PNG/WebP keep transparency; JPEG/BMP
   are flattened onto a white background.

### Batch processing

**File ▸ Batch Process** (Ctrl+B) opens a dialog where you can add individual
files or a whole folder, choose an output folder, a filename suffix
(e.g. `_wm`), and an output format. It applies the watermark settings currently
configured in the main window to every image.

## Development

The watermark compositing lives in `watermark/engine.py` and is pure Pillow
(no Qt), so it can be tested headlessly:

```sh
uv run pytest
```

### Project layout

| Path | Purpose |
| --- | --- |
| `watermark/engine.py` | Pillow compositing: text/image/tiled rendering, export |
| `watermark/config.py` | `WatermarkConfig` — shared settings for preview & batch |
| `watermark/main_window.py` | Main window, menus, open/save, preview wiring |
| `watermark/preview_view.py` | Preview with drag-to-place |
| `watermark/controls_panel.py` | All the editing controls |
| `watermark/batch_dialog.py` | Threaded batch export |
| `watermark/image_utils.py` | Pillow ↔ Qt conversion, file filters |
| `tests/test_engine.py` | Headless engine tests |
