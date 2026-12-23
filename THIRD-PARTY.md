# What Phosphor Photo stands on

Phosphor Photo's own code is GPL-3.0-or-later. **This page lists only what the app uses today.**
Candidates for planned features are in [docs/LICENSING.md](docs/LICENSING.md). This lists what it installs and uses, read
from each package's own metadata (`*.dist-info`) on 2026-12-13, at the versions named. The
reasoning is in [docs/LICENSING.md](docs/LICENSING.md). It's a careful reading, not legal advice.

## Python packages

| package | version read | licence (as the package declares it) | with GPL-3.0-or-later |
|---|---|---|---|
| PySide6-Essentials, shiboken6 (Qt 6) | 6.12.1 | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only (choice) | yes: used under LGPL-3.0 (or GPL-3.0) |
| rawpy | 0.28.0 | MIT; its wheel ships LibRaw (LGPL-2.1 text in `LICENSE.LibRaw`; LibRaw is dual LGPL-2.1 / CDDL-1.0), plus LittleCMS, libjpeg and Jasper | yes (dynamic libraries) |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0; wheel carries OpenBLAS and libgfortran/libquadmath (GPL-3.0 with the GCC runtime exception) | yes |
| OpenCV | 4.14.0 in our packages, compiled by us with libpng, libtiff and zlib only; `install.sh` uses the opencv-python-headless wheel, see below | Apache-2.0 | yes (Apache-2.0 with GPL-3.0; not with GPL-2.0) |
| Pillow | 13.0.0 | MIT-CMU | yes |
| Phosphor Icons (SVG files in `src/phosphor_photo/assets/icons`) | 2.1.1 | MIT, text beside the files | yes |
| pytest (development only) | 9.1.1 | MIT | not shipped |

## Optional, separate programs

| program | licence | how it's used |
|---|---|---|
| exiftool | Perl Artistic / GPL (choice) | called as a separate process to copy metadata into exports, if you've installed it. Phosphor Photo doesn't ship it |

## Inside the RPM and the AppImage

Both carry the same folder, built by `scripts/build-bundle.sh`. Every licence text is in its
`doc/licenses`, and `doc/SOURCES.txt` says where each source is.

| component | licence | note |
|---|---|---|
| CPython 3.12.16 and what is compiled into it (python-build-standalone) | Python-2.0.1 and others | texts in `licenses/python` |
| Qt 6.12.1 and its parts (ICU, FreeType, HarfBuzz, libjpeg, libpng...) | LGPL-3.0-only and others | texts in `licenses/qt`; separate `.so` files, so you can replace them |
| LibRaw, JasPer, LittleCMS, libjpeg, libgomp (in rawpy) | LGPL-2.1 or CDDL-1.0; JasPer-2.0; MIT; IJG and BSD-3-Clause; GPL-3.0 with the GCC runtime exception | separate `.so` files |
| OpenBLAS, libgfortran, libquadmath (in NumPy) | BSD-3-Clause; GPL-3.0 with the GCC runtime exception; LGPL-2.1 | |
| libtiff, libwebp, openjpeg, freetype and others (in Pillow) | see Pillow's own licence file | |
| libpng, libtiff, zlib (in our OpenCV) | libpng-2.0, libtiff, Zlib | |
| libxcb-cursor (AppImage only) | MIT | the RPM asks `dnf` for it |
| AppImage runtime (AppImage only) | MIT | the self-mounting wrapper |

To replace the LGPL libraries: they are plain files under `/usr/lib64/phosphor-photo` (RPM), or
unpack the AppImage with `--appimage-extract`.

## Said plainly

- **0.1.1 and 0.1.2's AppImage carried the opencv-python-headless wheel**, which contains FFmpeg,
  OpenSSL 1.1 and **Intel IPP, which is closed source**. That was a mistake: we should have read it before
  shipping. From 0.2.0 our packages compile OpenCV without them. `install.sh` still downloads
  that wheel from PyPI to your own computer; we don't distribute it.
- **AI models** (later) are loaded by the user and never shipped, so their licences stay
  with their authors. See [docs/AI-MODELS.md](docs/AI-MODELS.md).
- **Not shipped by Phosphor Photo:** NVIDIA CUDA / TensorRT libraries (for the later GPU
  features). Your computer fetches them; this project never redistributes them.

## Test data

`tests/data/synthetic.dng` was generated for this project (a brightness ramp, no camera
data) and is covered by the project licence. The real-camera test uses a file you supply.
The public-domain Lumix S5IIX samples at raw.pixls.us were used in development; they are
not in this repository.
