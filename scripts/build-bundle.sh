#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
# Build the one self-contained folder that both the RPM and the AppImage carry:
#   DEST/bin/phosphor-photo   the launcher
#   DEST/python/              CPython, Qt (PySide6), NumPy, rawpy with LibRaw, Pillow, OpenCV, the app
#   DEST/doc/                 licences, notices, SOURCES.txt
#
#   scripts/build-bundle.sh DEST          DEST must not exist yet
#
# Works offline from vendor/ (scripts/fetch-vendor.sh fills it). Needs bash, python3, cmake, make,
# g++, and readelf. BUNDLE_XCB_CURSOR=1 also carries this machine's libxcb-cursor (the AppImage does;
# the RPM asks dnf for it).
set -euo pipefail
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
. "$SRC/scripts/pins.sh"
[ $# -eq 1 ] || die "usage: scripts/build-bundle.sh DEST"
[ ! -e "$1" ] || die "$1 already exists; give a new folder"
V="$SRC/vendor"
[ -d "$V/wheels" ] || die "vendor/ is missing: run scripts/fetch-vendor.sh first"
for t in readelf cmake make g++; do command -v $t >/dev/null || die "$t is missing: run build-aux/setup-build-deps.sh"; done
mkdir -p "$1"; D="$(cd "$1" && pwd)"

say "Phosphor Photo $(app_version "$SRC"): CPython $PY_FULL"
echo "$PBS_SHA_INSTALL  $V/$PY_INSTALL" | sha256sum -c --quiet -
tar xzf "$V/$PY_INSTALL" -C "$D"
PYBIN="$D/python/bin/python3"
SP="$D/python/lib/python$PY/site-packages"

say "Python packages (hash-checked again)"
PIP_ROOT_USER_ACTION=ignore "$PYBIN" -I -m pip install --quiet --no-cache-dir --disable-pip-version-check \
    --break-system-packages --no-compile --no-index --find-links "$V/wheels" --no-deps --require-hashes \
    -r "$SRC/packaging/bundle-requirements.txt"
got_qt="$("$PYBIN" -I -c 'from PySide6.QtCore import qVersion; print(qVersion())')"
[ "$got_qt" = "$QT_VERSION" ] || die "PySide6 brought Qt $got_qt, scripts/pins.sh says $QT_VERSION"

say "OpenCV, from source (a few minutes)"
bash "$SRC/scripts/build-opencv.sh" "$D/python"
cp -r "$SRC/src/phosphor_photo" "$SP/"

say "Licences and notices"
bash "$SRC/scripts/copy-notices.sh" "$D/doc" "$SP"
if [ "${BUNDLE_XCB_CURSOR:-0}" = 1 ]; then
    cursor=""; lic=""
    for c in /usr/lib64/libxcb-cursor.so.0 /usr/lib/x86_64-linux-gnu/libxcb-cursor.so.0 /usr/lib/libxcb-cursor.so.0; do
        if [ -e "$c" ]; then cursor="$c"; break; fi
    done
    for c in /usr/share/licenses/xcb-util-cursor/{COPYING,LICENSE} /usr/share/doc/xcb-util-cursor/COPYING \
             /usr/share/doc/libxcb-cursor0/copyright; do
        if [ -f "$c" ]; then lic="$c"; break; fi
    done
    [ -n "$cursor" ] && [ -n "$lic" ] \
        || die "libxcb-cursor or its licence is not on this machine. Rocky/Fedora: sudo dnf install xcb-util-cursor"
    cp -L "$cursor" "$SP/PySide6/Qt/lib/libxcb-cursor.so.0"
    cp "$lic" "$D/doc/licenses/libxcb-cursor-MIT.txt"
fi

say "Removing what the app never loads"
python3 "$SRC/scripts/bundle_trim.py" --python "$D/python"

mkdir -p "$D/bin"
cat > "$D/bin/phosphor-photo" <<'SH'
#!/bin/sh
# Phosphor Photo with its own Python, isolated from what this computer has.
HERE="$(dirname "$(dirname "$(readlink -f "$0")")")"
unset PYTHONHOME PYTHONPATH PYTHONSTARTUP
exec "$HERE/python/bin/python3" -I -m phosphor_photo "$@"
SH
chmod 755 "$D/bin/phosphor-photo"
# unchecked-hash: the folder is read-only once installed, so Python must never want to rewrite these.
"$PYBIN" -I -m compileall -q -f --invalidation-mode unchecked-hash -s "$D" -p /phosphor-photo \
    "$D/python/lib/python$PY" >/dev/null

say "Does it work?"
QT_QPA_PLATFORM=offscreen "$D/bin/phosphor-photo" --check
say "Bundle ready: $D ($(du -sh "$D" | cut -f1))"
