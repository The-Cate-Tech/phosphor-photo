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

`.github/workflows/ci.yml` runs the suite on every push. The AppImage is built and tested on
Rocky with `bash scripts/build-appimage.sh` (needs network), then attached to the draft that
`release.yml` makes. `--check` and `--version` run the packaged app headless.

## A real RAW

One test is skipped unless you point it at a file:

```bash
PHOSPHOR_TEST_RAW=/path/to/photo.RW2 QT_QPA_PLATFORM=offscreen python -m pytest -q
```

## What has and hasn't been tested (recorded for 0.1.0)

- Tested: RW2 from a Lumix S5IIX (full and half-size decode), a synthetic DNG, JPEG/PNG/TIFF, export round trips, the headless UI flow. 81 tests pass.
- **Not recorded here as tested:** `install.sh` end to end, any non-Panasonic RAW, V-Log on a real V-Log photo (only the published reference values), a real display (rendering was checked through offscreen screenshots).

0.1.1's AppImage was built and tested on Rocky Linux (see CHANGELOG).

Desqueeze (on `main` since 2026-12-22): sizes, S35 crop, round subjects staying round in JPEGs of
four camera orientations, RAW orientation, and a Lumix S5IIX RW2 through the window and export.
127 tests pass, 1 skipped without a real RAW. **Not tested:** a photo from a real anamorphic lens.

A 0.1.2 AppImage was also built and tested headless on a Debian-family machine on 2026-12-22:
self-check, icon, and an RW2 opened, desqueezed and exported with its bundled Python. The release
file still gets built and checked on Rocky.

## How planned features will be tested

- **New engine:** every operation compared with the current pipeline on the same files.
- **Old edits:** a set of saved `.phph` files must render the same in every new version.
- **Masks and frequency separation:** splitting and recombining must give back the original within rounding.
- **Catalogue:** delete the database, rebuild it from the sidecars, compare.
- **XMP:** round trips through darktable and digiKam, with their own fields intact.
- **Colour:** soft-proof numbers checked against LittleCMS's own tools.
- **Models:** damaged and oversized files must fail cleanly without touching open work.
- **Offline:** main flows run with networking switched off.
- **Packages:** install, run, upgrade and remove on clean Rocky 10 and Fedora.
