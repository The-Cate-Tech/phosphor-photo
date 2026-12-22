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
| numpy | 2.5.3 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0; wheel carries OpenBLAS and libgfortran/libquadmath (GPL-3.0 with the GCC runtime exception) | yes |
| opencv-python-headless | 5.0.0.93 | Apache-2.0; the wheel redistributes FFmpeg and other libraries (see its `LICENSE-3RD-PARTY.txt`) | yes (Apache-2.0 with GPL-3.0; not with GPL-2.0) |
| Pillow | 13.0.0.post1 | MIT-CMU | yes |
| qtawesome (+ QtPy) | 1.4.2 (QtPy 2.4.3) | MIT | yes |
| Phosphor Icons (font inside qtawesome) | 1.3.0 | MIT (upstream's stated licence) | yes |
| pytest (development only) | 9.1.1 | MIT | not shipped |

## Optional, separate programs

| program | licence | how it's used |
|---|---|---|
| exiftool | Perl Artistic / GPL (choice) | called as a separate process to copy metadata into exports, if you've installed it. Phosphor Photo doesn't ship it |

## Native libraries inside the wheels

Listed from the wheels' own `*.libs` folders: libgomp, libjasper, libjpeg, liblcms2 (rawpy);
libgfortran, libquadmath, OpenBLAS (numpy); libavcodec, libavformat, libavutil, libswscale,
libswresample, libaom, libavif, libvpx, libpng, libssl/libcrypto 1.1.1 (opencv); libtiff,
libwebp, libopenjp2, freetype, harfbuzz and others (Pillow); the Qt 6 libraries (PySide6).

## Extra, in the AppImage only

| component | licence | note |
|---|---|---|
| CPython (the manylinux build from python-appimage) | PSF-2.0 | the interpreter the app runs on |
| libxcb-cursor, libxcb-icccm, -image, -keysyms, -render-util, -xinerama, -xkb (Debian/Ubuntu builds) | MIT | bundled so Qt's X11 plugin starts on desktops without them |
| libxkbcommon-x11 | MIT | same |
| AppImage runtime | MIT | the self-mounting wrapper |

Everything the AppImage carries is unpacked with `--appimage-extract`, so users can replace
the LGPL libraries (Qt, LibRaw) as the LGPL requires. Source for the app is this repository;
the tag matches the release.

## Not done yet, and said plainly

- **OpenCV's bundled FFmpeg:** its build flags were not read out of the binary. Phosphor
  Photo calls no OpenCV video code, but the library is in the wheel. The Phosphor audit
  (`phosphor/docs/LICENSING.md`) did read FFmpeg's flags for PyAV. **Still open, and 0.1.1 has
  shipped, so this is overdue.** The planned RPM avoids it by using the system's OpenCV.
- **The Phosphor Icons font licence** is taken from the upstream project's stated MIT
  licence. qtawesome's wheel carries no separate licence file for that font. Confirm and add the notice.
- **opencv-python-headless bundles OpenSSL 1.1.1k**, which is end-of-life. Phosphor Photo
  makes no network connections, so it isn't reachable from here, but the
  0.1.2 AppImage does carry OpenSSL 1.1 (from its base Python). Drop it in a later build.
- **AI models** (later) are loaded by the user and never shipped, so their licences stay
  with their authors. See [docs/AI-MODELS.md](docs/AI-MODELS.md).
- **Not shipped by Phosphor Photo:** NVIDIA CUDA / TensorRT libraries (for the later GPU
  features). Your computer fetches them; this project never redistributes them.

## Test data

`tests/data/synthetic.dng` was generated for this project (a brightness ramp, no camera
data) and is covered by the project licence. The real-camera test uses a file you supply.
The public-domain Lumix S5IIX samples at raw.pixls.us were used in development; they are
not in this repository.
