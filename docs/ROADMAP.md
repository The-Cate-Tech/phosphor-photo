# Roadmap

Roughly in order. Nothing here is promised, and no dates are given. Feature IDs (A1, C4...)
are explained in [FEATURES.md](FEATURES.md).

**Main target: an RPM on Rocky Linux / RHEL 10, installed and updated from the Phosphor repository.** The suite's other
formats (AppImage, Flatpak, .deb, Arch package, tarball) come on top of that, never instead.

## Released: 0.1.1 (2026-12-21)

RW2 / DNG / JPEG / PNG / TIFF, light, colour, HSL, curve, grading wheels, `.cube` LUTs,
V-Log input, detail, vignette, copy/paste looks, export, AppImage.

## 0.2, "Frame it, install it" (built 2026-12-23)

Small on purpose. It fixes the most obvious gaps and proves the packaging.

| what | why now | state |
|---|---|---|
| Anamorphic desqueeze, full frame and S35 (L2) | The author's own lenses need it, and few photo tools offer it | **in 0.1.2**, needs checking on real anamorphic photos |
| Side-panel fix: `+` buttons and reset icons were clipped | A visible bug in 0.1.1 | **in 0.1.2** |
| Crop and straighten (E4) | The biggest missing basic | **done** |
| Export many photos at once | Grading a shoot was possible, exporting it wasn't. Moved up from 0.3 | **done** |
| RPM for Rocky / RHEL 10 and Fedora (L5) | The main target should have the native package | **done** for EL 10, see [PACKAGING.md](PACKAGING.md) |
| Choose what camera data an export carries | Exports can carry GPS | **done**, location out by default |
| Bug pass on a real desktop | Only headless tests have been thorough | **still open** |
| Real-photo checks: V-Log, anamorphic | Both rest on maths and synthetic tests so far | needs sample files |

**Still open:** a real V-Log photo, a real anamorphic photo, and a pass on a real desktop by hand.

## Gate: the engine decision, before 0.3

Today's pipeline is Python on the CPU. It can't carry layers on a 24-megapixel file. Two small
prototypes get measured and one is picked: [ARCHITECTURE.md](ARCHITECTURE.md). **No layer or
mask work starts before this is settled**, because everything after it sits on top.

## 0.3, "True colour"

New engine, wide-gamut working space (V-Gamut stops clipping), Kelvin white balance and camera
profiles (H1), lens corrections (H2), perspective (E4), soft-proofing (G1), ICC in every
export, tetrahedral LUT interpolation, `.3dl` and HALD LUTs, more accurate demosaic.

## 0.4, "Local adjustments"

The shared mask engine: range masks with add / subtract / intersect (C1, G3), refine edge
(C2), quick select (C4), editable feather (C5), brush, graduated and radial (H3, H4), edge-aware
detail (H5), dust spots (D4), basic clone (D6).

## 0.5, "Catalogue"

Rebuildable catalogue (A1), variants and snapshots (A2), collections (A3), XMP sidecars that
play well with darktable and digiKam (A4).

## 0.6, "Your models"

User-loaded models, GGUF first: click-to-select, background, depth masks (C3, C4), denoise,
upscale, and plain-language commands through Phosphor (L4). See [AI-MODELS.md](AI-MODELS.md).

## 0.7, "Layers"

The big one: a develop layer inside a layered document with one history (B1 to B4),
adjustment layers (F1), blend modes (F3), groups (F4), live objects and filters (E1, E3).

## 0.8, "Retouch"

Fill (D1, D2), patch (D3), healing (D5), full clone (D6), dodge / burn / sponge (I2),
frequency separation (I3).

## 0.9, "Finish and repeat"

Recipes and batches (J1 to J3), layer states (E5), simple live text (K1), shadow and stroke (F2).

## 1.0, "Print"

CMYK conversion and plate preview (G2), print layout (G4), and a file format we promise to
keep reading.

## Later, or maybe not

Linked objects (E2), free warp (E4), perspective clone (I1), custom black generation (G2),
full typography, text on a path and vector tools (K1 to K3), Windows build.

## If time runs short

Cut from the bottom. **0.2 to 0.5 plus 0.7 is the product.** Text, vectors, layer styles and
CMYK are the first things to drop; masks, colour and the shared history are the last.
