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

- **Anamorphic desqueeze is part of geometry, before rotation.** The squeeze runs along the sensor's long side whichever way the camera was held, so: S35 crop, then desqueeze, then rotate and flip.
- **Squeeze factor and sensor area are separate choices.** The factor belongs to the lens; full frame vs S35 only decides whether the centre 1.5× area is cut out of a full-frame file (an S35 lens on a full-frame body vignettes). A file already cropped in camera needs no cut, so it has its own option rather than being guessed from pixel counts.
- **Stretch the width by default.** It keeps every recorded pixel (the file gets wider); squashing the height is offered for people who need the original pixel width. Stretching uses bicubic with negatives clamped; squashing uses area averaging.
- **The lens setting is not part of a look.** Pasting a grade from a spherical photo must not undo a desqueeze, so it has its own "Apply to selected photos".
- **Export long edge means the finished picture**, after desqueeze and crop, so "2048 px" gives 2048 px.

## Technology

- **PySide6 (Qt 6), LGPL.** Licence-compatible with GPL-3, good colour/GUI tooling, ships as wheels.
- **rawpy / LibRaw** for RAW decoding. The wheel has no GPL demosaic packs, so AMaZE is unavailable; DHT is used for full decodes and AHD for the fast half-size one.
- **opencv-python-headless**, not opencv-python: the full wheel bundles its own Qt and fights PySide6's.
- **CPU pipeline for 0.1.** numpy + OpenCV, optimised where profiling showed it mattered (tone-curve table lookup, LUT trilinear in flat planes). A GPU pipeline is the roadmap's big item and needs a design of its own.
- **Phosphor Icons via qtawesome (`ph.` prefix)**, as asked. Icon names are validated by `tests/test_icons.py` so a bad name can't ship.

## Safety and privacy

- **No network code.** Nothing phones home. See PRIVACY.md.
- **LUT names from sidecars can't escape the library folder.** A hostile `.phph` can't make the app read another path.
- **Exports never overwrite the original** and are written atomically through a `.partial` file.
- **AI models (later): ONNX and safetensors only, never pickle.** Pickle files can run code when loaded. See AI-MODELS.md.

## Packaging

- **AppImage built with python-appimage** (a relocatable manylinux Python plus pip-installed wheels), not PyInstaller or a Flatpak first. It keeps the build to one script, works on any distro with glibc 2.28+, and uses the same wheels `install.sh` does. Flatpak and an RPM stay on the roadmap.
- **manylinux_2_28 base**, because PySide6's wheels need it. That sets the floor at glibc 2.28.
- **xcb helper libraries are bundled** (libxcb-cursor and friends, taken from Debian/Ubuntu, all MIT-licensed) because Qt's X11 plugin needs them and many distros don't ship them by default.
- **Built and published by GitHub Actions on a tag**, so a release file can be traced to a commit and anyone can rebuild it. The workflow runs the tests and a headless smoke test of the packaged app first.
- **The icon is a PNG in the AppImage and an SVG in the window.** The AppImage format wants a raster; the app itself draws the SVG so it stays sharp.
