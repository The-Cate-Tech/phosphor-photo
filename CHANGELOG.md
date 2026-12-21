# Changelog

## 0.2.0

- **Anamorphic desqueeze** (new Anamorphic section). Pick the lens's squeeze: 1.25×, 1.33×, 1.5×,
  1.55×, 1.6×, 1.65×, 1.8×, 2.0×, or type any value up to 2.5×. Pick the sensor area: **full frame**,
  **S35 lens on a full-frame photo** (keeps the centre S35 area, the same 1.5× crop as the camera's
  APS-C mode, so the vignetted edges go), or **S35 / APS-C photo already cropped in camera**.
  Desqueeze by stretching the width (all detail kept) or squashing the height (pixel width kept).
  It's saved per photo, kept in before/after, and **Apply to selected photos** copies it to a whole
  shoot without touching their grades. Export sizes mean the finished, desqueezed picture.
- Fix: the side panel was a few pixels wider than its space, clipping the `+` buttons and reset icons.
  Long section titles and drop-down entries no longer widen it.

- **AppImage**: `scripts/build-appimage.sh` builds a single-file AppImage (relocatable Python, Qt and
  the xcb helper libraries bundled, icon embedded). A GitHub workflow runs the tests, builds it,
  smoke-tests it headless and, for a `v*` tag, attaches it and a `SHA256SUMS` file to the release.
- `phosphor-photo --version` and `--check` (builds the window, checks the icon and RAW decoder load).

- `−` / `+` nudge buttons beside every slider (Shift = ten steps, hold to repeat).
- **Add LUT…** is now a browser: pick a folder, it searches subfolders for `.cube` files (skipping hidden folders, with limits so a huge folder can't hang it), filter by name, add several at once. It remembers the last folder and suggests common ones (including DaVinci Resolve's LUT folders). Broken LUTs are refused with a reason.

## 0.1.0 (first working version)

The first version. A RAW and JPG editing and grading station for Linux.

- Opens RW2 (Panasonic Lumix) and DNG, plus JPEG, PNG and TIFF. Other LibRaw formats are
  switched on but untested.
- Non-destructive: edits are saved beside the photo as `<photo>.phph`; the original is never written.
- Light (exposure, contrast, highlights, shadows, whites, blacks), colour (relative
  temperature and tint, vibrance, saturation), HSL in eight bands, a monotone-cubic tone
  curve, lift / gamma / gain colour wheels, .cube LUTs (1D and 3D) with a strength
  slider, sharpen, clarity, noise reduction, vignette, rotate and flip.
- Filmstrip with embedded-JPEG thumbnails, before/after, clipping overlay, histogram,
  100% zoom, undo/redo, copy/paste a look across selected photos, look files.
- Export to JPEG, 16-bit PNG and 16-bit TIFF (sRGB), with optional resize; metadata is
  copied when `exiftool` is installed.
- **V-Log input**: mark a photo as Panasonic V-Log / V-Gamut (Input section) and it is decoded to
  ordinary light before grading. Curve checked against Panasonic's published reference points.
  V-Gamut colours outside sRGB are clipped for now.
- RAWs open with an automatic baseline exposure (kept apart from the Exposure slider).

Not in this version: crop, masks, GPU processing, AI models, batch export. See
[docs/ROADMAP.md](docs/ROADMAP.md) for what's next and why.
