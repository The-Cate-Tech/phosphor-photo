#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
#
# Builds Phosphor-Photo-<version>-x86_64.AppImage into ./dist.
#
# Run it on Debian/Ubuntu (the GitHub workflow does). It needs network access (PyPI, GitHub, apt).
# It wraps a relocatable "manylinux" Python (python-appimage), so the result runs on old and
# new distros alike; the only thing taken from this machine is a handful of xcb helper
# libraries that Qt's X11 plugin needs, which it bundles so users don't have to install them.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYVER="${PYVER:-3.12}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$HERE/dist"

VERSION="$(python3 - "$HERE/pyproject.toml" <<'PY'
import re, sys
print(re.search(r'^version\s*=\s*"([^"]+)"', open(sys.argv[1]).read(), re.M).group(1))
PY
)"
echo "== Phosphor Photo $VERSION, Python $PYVER"

# ---- 1. the app as a wheel
python3 -m pip wheel --quiet --no-deps "$HERE" -w "$WORK/wheel"
WHEEL="$(basename "$(ls "$WORK"/wheel/phosphor_photo-*.whl)")"

# ---- 2. the recipe: entrypoint, desktop file, icon, metadata, requirements
RECIPE="$WORK/recipe"
cp -r "$HERE/packaging/appimage" "$RECIPE"
cp "$WORK/wheel/$WHEEL" "$RECIPE/"
echo "./$WHEEL" >"$RECIPE/requirements.txt"
# keep the icon the same one the app shows in its window
rsvg-convert -w 256 -h 256 "$HERE/data/phosphor-photo.svg" -o "$RECIPE/phosphor-photo.png" 2>/dev/null || true

# ---- 3. xcb helper libraries Qt needs (bundled under usr/lib)
EXTRA="$WORK/extra"
mkdir -p "$EXTRA" "$WORK/debs"
(
    cd "$WORK/debs"
    apt-get download libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
        libxcb-render-util0 libxcb-xinerama0 libxcb-xkb1 libxkbcommon-x11-0 >/dev/null
    for d in ./*.deb; do dpkg -x "$d" "$WORK/debs/x"; done
)
mkdir -p "$EXTRA/usr/lib"
cp -a "$WORK"/debs/x/usr/lib/x86_64-linux-gnu/libxcb-*.so.* "$WORK"/debs/x/usr/lib/x86_64-linux-gnu/libxkbcommon-x11.so.* "$EXTRA/usr/lib/"

# ---- 4. build
python3 -m pip install --quiet --upgrade python-appimage
# PySide6's wheels are manylinux_2_28, so the base Python must be too (glibc 2.28: RHEL 8+, Debian 10+, Ubuntu 18.10+).
# BASE_IMAGE (optional): a python-appimage base .AppImage already on disk, for machines that can't reach the GitHub API.
BASE=()
[[ -n "${BASE_IMAGE:-}" ]] && BASE=(-b "$BASE_IMAGE")
( cd "$WORK" && python3 -m python_appimage build app -p "$PYVER" -l manylinux_2_28_x86_64 -n phosphor-photo \
    -x "$EXTRA/usr" "${BASE[@]}" -- "$RECIPE" )

OUT="$(ls "$WORK"/phosphor-photo*.AppImage "$WORK"/*.AppImage 2>/dev/null | head -1)"
[[ -f "$OUT" ]] || { echo "build produced no AppImage" >&2; exit 1; }
FINAL="$HERE/dist/Phosphor-Photo-$VERSION-x86_64.AppImage"
mv "$OUT" "$FINAL"
chmod +x "$FINAL"
echo "== built $FINAL ($(du -h "$FINAL" | cut -f1))"
