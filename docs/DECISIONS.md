# Decisions, and why

Newest decisions go at the bottom of each section. If you change one, say why here.

## Product

- **RW2 first.** The gap this fills is Lumix RW2 support on Linux. DNG comes free with it. Other LibRaw formats are switched on but labelled untested until someone checks their colours on real files.
- **Non-destructive, sidecar `.phph`.** Originals are never written. JSON, readable, tolerant on load (unknown keys ignored, bad values fall back to defaults) so an old file never crashes a newer version.
- **A fixed pipeline order** (see `core/pipeline.py`). The same slider must always mean the same thing, so the order isn't user-editable.
- **Linear-light editing.** Exposure and white balance act on scene-linear light; the display-referred tools (curves, HSL, wheels, LUT) act after sRGB encoding, where .cube LUTs expect to be applied.
- **RAW baseline exposure kept out of the sliders.** Linear RAW is dark. An automatic, quarter-stop-rounded baseline is applied at load so the Exposure slider starts at 0 on a sensible picture. Cost: it's a hidden number. It's shown in the status bar.
- **Relative temperature/tint, not Kelvin.** Real Kelvin needs per-camera matrices. Honest relative sliders beat a fake Kelvin readout.
- **V-Log is an input setting, not a LUT.** It's a per-photo property of the file, so it lives outside the "look" (copy/paste look doesn't carry it). The curve is Panasonic's published formula; the V-Gamut matrix is computed from the published primaries and tested (white stays white).
- **Working space is still sRGB primaries.** V-Gamut colours outside it clip. A wide-gamut working space would touch every stage and every LUT; it's a deliberate later step, not an oversight.
- **Anamorphic desqueeze is part of geometry**, in this order: S35 crop, desqueeze, then the user's rotate and flip.
- **The squeezed side is the photo's long side, not always its width.** Decoders turn sideways shots upright before the app sees them, so in a portrait shot the squeeze is vertical. The first version always stretched the width and would have distorted every portrait photo; tests now cover each camera orientation. A manual choice exists for photos cropped earlier or lenses mounted turned.
- **Squeeze factor and sensor area are separate choices.** The factor belongs to the lens. Full frame or S35 only decides whether the centre 1.5× area is cut out.
- **The lens list is a starting point, not the truth.** Printed squeeze factors are often a little off and can change with focus. We start at reported values where we found any, name the source, and give people a ring to measure with.
- **Stretching is the default**, because it keeps every recorded pixel.
- **The lens setting is not part of a look.** Pasting a grade must not undo a desqueeze, so it has its own "Apply to selected photos".
- **Export size means the finished picture**, after crop and desqueeze.

## Technology

- **PySide6 (Qt 6), LGPL.** Licence-compatible with GPL-3, good colour/GUI tooling, ships as wheels.
- **rawpy / LibRaw** for RAW decoding. The wheel has no GPL demosaic packs, so AMaZE is unavailable; DHT is used for full decodes and AHD for the fast half-size one.
- **opencv-python-headless**, not opencv-python: the full wheel bundles its own Qt and fights PySide6's.
- **CPU pipeline for 0.1.** numpy + OpenCV, optimised where profiling showed it mattered (tone-curve table lookup, LUT trilinear in flat planes). A GPU pipeline is the roadmap's big item and needs a design of its own.
- **Renders run on a plain Python thread, not one Qt job object per render.** The first version could free a job while Qt was still finishing it, which lost results and froze the picture. Late results are now shown rather than dropped, so a drag looks live.
- **Phosphor Icons, as the few SVG files we use** (qtawesome until 0.1.2). One less dependency, and the licence text ships beside them. Icon names are validated by `tests/test_icons.py` so a bad name can't ship.

## Safety and privacy

- **No network code.** Nothing phones home. See PRIVACY.md.
- **LUT names from sidecars can't escape the library folder.** A hostile `.phph` can't make the app read another path.
- **Exports never overwrite the original** and are written atomically through a `.partial` file.
- **AI models (later): GGUF first, ONNX second, never pickle.** Pickle files can run code when loaded. *Changed 2026-12-22 from "ONNX and safetensors only"; the reason is P7 below.*

## Packaging

- **AppImage built with python-appimage** (a relocatable manylinux Python plus pip-installed wheels), not PyInstaller or a Flatpak first. It keeps the build to one script, works on any distro with glibc 2.28+, and uses the same wheels `install.sh` does. Flatpak and an RPM stay on the roadmap.
- **manylinux_2_28 base**, because PySide6's wheels need it. That sets the floor at glibc 2.28.
- **xcb helper libraries are bundled** (libxcb-cursor and friends, taken from Debian/Ubuntu, all MIT-licensed) because Qt's X11 plugin needs them and many distros don't ship them by default.
- **Built and tested on Rocky, not by GitHub** (changed 2026-12-21). A tag makes an empty draft release; the files are built and tested on Rocky and attached by hand, so what people download is exactly what was tested. *Before this, GitHub Actions built the AppImage.*
- **The icon is a PNG in the AppImage and an SVG in the window.** The AppImage format wants a raster; the app itself draws the SVG so it stays sharp.

## Plan for the unified workflow (2026-12-22)

These are decisions about direction. No code exists for them yet.

- **P1. The shared history is the product.** RAW developing and layers in one editable graph. When two features compete for time, the one that serves this wins.
- **P2. Masks before layers.** Layers, brushes, range masks and models all need the same mask. Building layers first would mean building masks twice.
- **P3. Engine decision before any of it.** The Python pipeline can't carry layers at 24 MP. Two prototypes, one measured job, then a choice. The current pipeline stays as the reference the new one is tested against.
- **P4. The catalogue is disposable, sidecars are the truth.** A database is quick and can break. Files next to photos are slow and survive. We want both, with the safe one in charge.
- **P5. XMP goes to sidecars, never into a RAW.** The original description asked for automatic write-back. Writing into the original would break the first rule of the app.
- **P6. Standard metadata, so people can leave.** Someone who can walk away without losing keywords is more likely to try us.
- **P7. GGUF first for models.** It matches the rest of the suite, holds data rather than code, and now has runtimes for vision models. ONNX is kept because photo denoisers use it. Models run in a separate process with no network.
- **P8. Models propose, people accept.** Same as every Phosphor app. Masks come before generated pixels because a wrong mask can be fixed by hand.
- **P9. No PatchMatch.** Adobe's patents on it are listed as active until 2031. See LICENSING.md.
- **P10. Dust spots early, big fills late.** Every RAW shooter has sensor dust. It's simple, low risk and useful years before generative fill is.
- **P11. RPM and AppImage first.** Two formats done properly beat six done badly. The RPM is native to Rocky, RHEL and Fedora; the AppImage covers everyone else.
- **P12. 0.2 stays small.** Desqueeze, crop, RPM, bug pass. Shipping often matters more for a young project than one enormous release.
- **P13. Text, vectors, layer styles and CMYK are last, and first to be cut.** Other programs do them well, and few photographers choose an editor for them.
- **P14. We don't claim to be the only one.** The first description said no such tool exists. Checking showed that some do, on Windows, and that RapidRAW is close on Linux. [LANDSCAPE.md](LANDSCAPE.md) says so, because a claim that one search disproves costs more trust than it earns.

## 0.2.0

- **The RPM carries its own libraries**, because a standard Rocky 10 has no EPEL. Reasons and the price: [PACKAGING.md](PACKAGING.md).
- **OpenCV is compiled by us.** The PyPI wheel's Intel IPP is closed source and doesn't sit with the GPL. 0.1.1 and 0.1.2 used that wheel.
- **App ID `io.github.the_cate_tech.PhosphorPhoto`**, like the rest of the suite. Changed now because it can't be changed quietly once stores know it.
- **Crop is stored as fractions of the straightened picture**, so it survives any size and any later change to the preview.
- **Straightening never leaves blank corners:** it uses the largest frame of the same shape that fits.
- **Turning or mirroring keeps the crop on the same part of the picture.**
- **Location is left out of exports by default.** People publish photos without thinking of GPS; someone who wants it can choose it.
- **Store pictures use drawn scenes** (`scripts/make-demo-photos.py`), so they hold nobody else's work.
