# Testing

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e . pytest
QT_QPA_PLATFORM=offscreen python -m pytest -q
```

The suite runs headless (no display needed): the pipeline maths, LUT parsing and
application, curves, V-Log reference points, the loader, export, every icon name, and a
scripted pass through the main window (open, edit, undo, LUT, zoom, sidecar, export).
Tests use their own temporary settings and LUT folders and never touch yours.

## AppImage and CI

`.github/workflows/release.yml` runs the suite, builds the AppImage, then runs the packaged
app headless (`--check`, `--version`) before publishing. Build one yourself on Debian/Ubuntu
with `bash scripts/build-appimage.sh` (needs network).

## A real RAW

One test is skipped unless you point it at a file:

```bash
PHOSPHOR_TEST_RAW=/path/to/photo.RW2 QT_QPA_PLATFORM=offscreen python -m pytest -q
```

## What has and hasn't been tested (0.1.0)

- Tested: RW2 from a Lumix S5IIX (full and half-size decode), a synthetic DNG, JPEG/PNG/TIFF, export round trips, the headless UI flow. 95 tests pass (1 skipped without a real RAW).
- **Not tested:** the AppImage build itself had not been run when this was written (the first CI run is its first test), installing on Rocky itself, `install.sh` end to end, any non-Panasonic RAW, V-Log on a real V-Log photo (only the published reference values), the desqueeze on a real anamorphic photo (checked with synthetic shapes and the S5IIX RW2), a real display (rendering was checked through offscreen screenshots).
