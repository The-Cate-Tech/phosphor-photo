# Changelog

## 0.2.0 (2026-12-23)

- **An RPM**, for the Phosphor repository, so Rocky and RHEL 10 install and update it from GNOME
  Software or with `dnf`. It needs nothing from EPEL.
- **Crop** (`C`): drag the frame, or lock it to 2.39:1, 1.85:1, 16:9, 3:2 and others, landscape or
  portrait. Saved with the photo and never destructive.
- **Straighten**: a fine slider to 20° either way, or **Level from a line**: draw along a horizon or
  a wall. No blank corners.
- **Export many photos at once** (`Ctrl+Shift+E`), each with its own edits. Existing files are never
  replaced, and one bad file doesn't stop the rest.
- **You choose what camera data an export carries.** Location is left out by default, including the
  place names and serial number Lumix cameras keep in their private notes. Embedded thumbnails are
  never copied, because they would show what you cropped away.
- **Fix: TIFF photos opened with red and blue swapped.** Present in 0.1.1 and 0.1.2. TIFFs that
  Phosphor Photo exported were right; opening one again wasn't.
- **Fix: "Rotate right" on a mirrored photo turned it left.**
- Fix: the selected thumbnail in the filmstrip was tinted blue.
- The AppImage and the RPM now carry the same parts, with an OpenCV we compile ourselves. The
  ready-made one brought FFmpeg, an expired OpenSSL and Intel's closed-source IPP along.
- The version and credit are in the status bar. The menu entry has a new internal name.

## 0.1.2 (2026-12-22)

- **Fix: the picture could stop updating.** Quick edits could lose a finished render, and the
  preview then stayed frozen until the photo was reopened. This bug is in 0.1.1.
- **Sliders are live.** The picture now follows a slider while you drag it, on a smaller preview
  that sharpens when you let go. Before, a fast drag showed nothing until you stopped.
- **Anamorphic desqueeze** (new Anamorphic section):
  - A lens list with Sirui lenses, starting at reported real values where we found them
    ([docs/LENSES.md](docs/LENSES.md)), plus plain factors.
  - A fine squeeze slider with `−` / `+` (0.005 steps), or type an exact value up to 2.5×.
  - **Measure from something round:** drag a ring round a wheel or plate and the squeeze is set.
  - **My lenses:** save a measured squeeze under a name.
  - Full frame, an S35 lens on a full-frame photo (keeps the centre 1.5× area), or already cropped
    to S35 in camera. Works for photos shot with the camera held sideways.
  - Saved per photo, kept in before/after, and **Apply to selected photos** covers a whole shoot
    without touching the grades. Export size means the finished picture.
- Fix: the side panel was a few pixels too wide, clipping the `+` buttons and reset icons.

Documentation:

- The plan for one offline workflow (catalogue, RAW developing, layers): new FEATURES,
  ARCHITECTURE, PACKAGING and LANDSCAPE pages, and a roadmap by release.
- Model plan is now GGUF first, ONNX second. Licensing covers planned dependencies, patents and names.
- Corrected pages that still described the old release process.

## 0.1.1 (2026-12-21, first release)

0.1.0 was tagged but never released (its AppImage build failed). 0.1.1 is the
first version with downloads, built and tested on Rocky Linux.

- **AppImage builds on Rocky/RHEL/Fedora too**, not only Ubuntu, and two packaging bugs are fixed
  (the app's wheel wasn't found, and newer appimagetool named the file differently).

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
