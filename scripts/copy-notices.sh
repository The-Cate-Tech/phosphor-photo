#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
# The licences and notices of everything in a package, and where the source is:
#   scripts/copy-notices.sh DOC_FOLDER SITE_PACKAGES
set -euo pipefail
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
. "$SRC/scripts/pins.sh"
D="$1"; SP="$2"; mkdir -p "$D/licenses"
cp "$SRC/LICENSE" "$SRC/THIRD-PARTY.md" "$SRC/TRADEMARKS.md" "$D/"
cp -r "$SRC"/licenses/* "$D/licenses/"
# what each Python package says about itself and about what it carries
for p in numpy rawpy pillow; do
    n=0
    while IFS= read -r f; do
        rel="${f#*.dist-info/}"; rel="${rel#licenses/}"
        cp "$f" "$D/licenses/$p-${rel//\//-}"; n=$((n + 1))
    done < <(find "$SP"/$p-*.dist-info -type f \( -iname 'LICEN*' -o -iname 'COPYING*' -o -iname 'NOTICE*' \) | sort)
    [ $n -gt 0 ] || die "$p has no licence file in its package"
done
cat > "$D/SOURCES.txt" <<TXT
Phosphor Photo $(app_version "$SRC"): where the source of everything in this package is.

Phosphor Photo (GPL-3.0-or-later)
  https://github.com/The-Cate-Tech/phosphor-photo/tree/v$(app_version "$SRC")
Qt $QT_VERSION (LGPL-3.0-only; the libraries are separate .so files, so you can put in your own build)
  https://download.qt.io/archive/qt/${QT_VERSION%.*}/$QT_VERSION/submodules/
Qt for Python $QT_VERSION: PySide6 and shiboken6 (LGPL-3.0-only)
  https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v$QT_VERSION
ICU (Unicode-3.0), inside the PySide6 wheel
  https://github.com/unicode-org/icu/releases
rawpy (MIT), with LibRaw (LGPL-2.1 or CDDL-1.0; a separate .so file), JasPer, LittleCMS and libjpeg
  https://pypi.org/project/rawpy/ (the source archive there contains LibRaw's source)
OpenCV $CV (Apache-2.0), with libpng, libtiff and zlib, compiled by scripts/build-opencv.sh
  $CV_URL
NumPy (BSD-3-Clause), with OpenBLAS and GCC's Fortran runtime; Pillow (MIT-CMU)
  https://pypi.org/ at the versions in packaging/bundle-requirements.txt
CPython $PY_FULL and the libraries compiled into it
  https://github.com/astral-sh/python-build-standalone/releases/tag/$PBS_RELEASE

Written offer: for three years from the date of this release, Dennis Godowsky will provide the
complete corresponding source code of the LGPL parts above, for no more than the cost of
providing it, to anyone who asks at https://github.com/The-Cate-Tech/phosphor-photo/issues
TXT
