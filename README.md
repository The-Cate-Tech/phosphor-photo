# Phosphor Photo

A RAW and JPG editing and grading station for Linux, in the Phosphor family.

![Phosphor Photo](docs/screenshot.png)

Open a Lumix **RW2**, a **DNG** or a **JPEG**, grade it with sliders, curves, colour wheels
and **.cube LUTs**, and export. Your originals are never touched: every edit is saved next
to the photo as a small `.phph` file.

It exists because RW2 (Panasonic Lumix) support is thin outside Windows. RAW decoding is
LibRaw's, and the editing is Phosphor Photo's own.

> **Status: 0.1.2, early.** It runs and it's tested (see
> [docs/TESTING.md](docs/TESTING.md)), but it's young. Read "What it doesn't do yet" below
> before you trust it with an important job.

## What it does

| | |
|---|---|
| **Input** | tell it a photo is Panasonic V-Log / V-Gamut and it converts it before grading (colours outside sRGB clip for now) |
| **Anamorphic** | desqueeze for full-frame and S35 lenses, landscape or portrait: Sirui lens list, fine slider, measure the squeeze from anything round, save your own lenses, apply to a whole shoot ([lenses](docs/LENSES.md)) |
| **Light** | exposure, contrast, highlights, shadows, whites, blacks, auto exposure |
| **Colour** | temperature and tint (relative, not Kelvin), vibrance, saturation |
| **HSL** | hue, saturation and luminance for eight colour bands |
| **Tone curve** | drag points on a monotone curve (it can't overshoot or invert tones) |
| **Grade** | lift / gamma / gain colour wheels, each with a luminance slider |
| **LUT** | **Add LUT…** opens a browser that searches a folder (and its subfolders) for `.cube` files, with a name filter and multi-select; pick one, set its strength. 1D and 3D |
| **Detail** | sharpen, clarity, luminance and colour noise reduction |
| **Vignette** | amount, midpoint, feather |
| **Geometry** | rotate in 90° steps, flip |
| **Workflow** | folder filmstrip, before/after, clipping overlay (J), histogram, 100% zoom, undo/redo, copy a look and paste it onto many photos, save/apply look files |
| **Export** | JPEG, 16-bit PNG, 16-bit TIFF; sRGB; optional resize; metadata copied if `exiftool` is installed |

![Grading tools](docs/screenshot-grade.png)

### Formats

| format | status |
|---|---|
| RW2 (Panasonic Lumix), DNG | **tested**, including a real Lumix S5IIX file |
| JPEG, PNG, TIFF (8 and 16-bit) | tested |
| CR2, CR3, NEF, ARW, RAF, ORF, PEF, SRW and other LibRaw formats | switched on, **not tested**. They should open, but nobody has checked the colours |

## Download (AppImage)

Releases carry a single-file AppImage that bundles its own Python, Qt and libraries, so
nothing needs installing:

```bash
chmod +x Phosphor-Photo-*-x86_64.AppImage
./Phosphor-Photo-*-x86_64.AppImage ~/Pictures
```

Get it from the [Releases page](https://github.com/The-Cate-Tech/phosphor-photo/releases)
and check it against `SHA256SUMS` (`sha256sum -c SHA256SUMS`). It needs glibc 2.28 or newer
(RHEL / Rocky 8+, Debian 10+, Ubuntu 18.10+) and, to start, FUSE 2 (`dnf install fuse-libs`,
`apt install libfuse2`); without FUSE run it with `--appimage-extract-and-run`. The AppImage
carries the Phosphor Photo icon; to get it into your menu, use a launcher such as AppImageLauncher.

## Install from source

Phosphor Photo is Python. `install.sh` makes its own virtual environment under
`~/.local/share/phosphor-photo` and adds a menu entry. It never uses `sudo`; if a system
library is missing it tells you which and the command to install it.

```bash
git clone https://github.com/The-Cate-Tech/phosphor-photo
cd phosphor-photo
bash install.sh
phosphor-photo ~/Pictures/some-folder
```

Needs Python 3.10 or newer. On Rocky / RHEL 10 and Fedora that is the system `python3`.
Qt needs a few X/Wayland helper libraries; `install.sh` checks for them.

An RPM for Rocky / RHEL 10 and Fedora is planned for the next release
([docs/PACKAGING.md](docs/PACKAGING.md)). Rocky is the first target; if something's missing
there, that's a bug worth reporting.

`exiftool` (optional) lets exports keep the camera's EXIF: `sudo dnf install perl-Image-ExifTool`.

## Using it

Open a photo or a folder (or drop one on the window). Arrow keys step through the folder
while the picture has focus.

| key | |
|---|---|
| `Ctrl+O` / `Ctrl+Shift+O` | open photo / folder |
| `Ctrl+E` | export |
| `Ctrl+Z` / `Ctrl+Shift+Z` | undo / redo |
| `\` | before / after |
| `J` | show clipped highlights (red) and crushed shadows (blue) |
| `Ctrl+0` / `Ctrl+1` | fit / 100% (double-click the picture toggles) |
| `Ctrl+[` / `Ctrl+]` | rotate left / right |
| `Ctrl+Shift+C` / `Ctrl+Shift+V` | copy look / paste look onto every selected photo in the filmstrip |
| `−` / `+` beside every slider | one step; Shift = ten steps; hold to repeat (a hold is one undo step) |
| double-click a slider, wheel or curve point | reset it |

Sliders only respond to the mouse wheel once you've clicked them, so scrolling the side
panel won't quietly change your picture.

**RAW files open with an automatic "baseline" exposure.** Linear RAW data is dark, so a
fresh RAW would look nearly black. The baseline is worked out from the file, rounded to a
quarter stop, shown in the status bar, and *not* part of your Exposure slider.

**Detail previews are approximate until you zoom to 100%.** Sharpening and noise reduction
are measured in pixels, so on a downsized preview they're an estimate. At 100% the app
renders the full-size image (a moment after you stop moving things) and that's the real thing.

## Files it writes

- `<photo>.phph` beside each photo you've edited. JSON, human-readable, safe to delete (the
  photo is unaffected; you lose the edits). A photo back at its defaults has no file.
- Your LUTs, copied into `~/.local/share/phosphor-photo/luts/`.
- Lenses you save, in `~/.local/share/phosphor-photo/lenses.json`.
- Exports, where you say.
- Window and preview-quality preferences, in the usual Qt settings location.

Nothing is sent anywhere. There is no network code in Phosphor Photo.

## What it doesn't do yet

Be honest with yourself about these before a paid job:

- **No crop or straighten yet.** Rotate/flip only.
- **No local adjustments (masks, gradients, brushes).**
- **Processing is on the CPU.** It's quick enough to be pleasant (about a second for
  everything-on at the default preview size on a modest 2-core test machine, much faster
  on a modern desktop CPU), but the GPU pipeline and the AI features are not built yet.
  See [docs/AI-MODELS.md](docs/AI-MODELS.md) for the design.
- **Colour is "LibRaw's good default", not a camera profile.** There is no per-camera
  tuning, no lens correction, and white balance is relative (no Kelvin readout).
- **RAW exports lose EXIF unless `exiftool` is installed.**
- Exports are sRGB only. No ICC profile is embedded in 16-bit PNG/TIFF.
- No ratings, flags or catalog, and no batch export (copy/paste look covers the grading half).
- Linux first. Developed against Rocky 10.x; not tested on Windows or macOS.

## Where it's going

**The plan: one editable history from RAW to finished picture.** Catalogue, RAW developing and
layers in one program, on your own machine, with the masks and settings still live at the end.
None of that is built yet.

**Next release, 0.2:** anamorphic desqueeze for full-frame and S35 lenses, crop and straighten,
an RPM, metadata stripping, and a bug pass.

| read | for |
|---|---|
| [ROADMAP](docs/ROADMAP.md) | what comes in which release |
| [FEATURES](docs/FEATURES.md) | every planned feature and why it's there |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | what has to change underneath |
| [AI-MODELS](docs/AI-MODELS.md) | local models you supply, GGUF first |
| [PACKAGING](docs/PACKAGING.md) | RPM and AppImage |
| [LANDSCAPE](docs/LANDSCAPE.md) | what else exists, and where we're behind |
| [LICENSING](docs/LICENSING.md) | licences, patents and names |
| [DECISIONS](docs/DECISIONS.md) | what we chose and why |

## Licence

GPL-3.0-or-later. Copyright (C) 2026 Dennis Godowsky. See [LICENSE](LICENSE),
[THIRD-PARTY.md](THIRD-PARTY.md) and [docs/LICENSING.md](docs/LICENSING.md) for what it
stands on. The names and logo are covered by [TRADEMARKS.md](TRADEMARKS.md): forks rename.

By Cate-Tech.
