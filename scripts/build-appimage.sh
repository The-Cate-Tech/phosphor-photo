#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
#
# Builds Phosphor-Photo-<version>-x86_64.AppImage into ./dist.
#
# Runs on Rocky/RHEL/Fedora (dnf) and Debian/Ubuntu (apt). It needs network access (PyPI, GitHub, the distro's repos).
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
# Absolute path: python-appimage copies the recipe's files elsewhere and runs
# pip from there, so a ./relative wheel isn't found.
echo "$RECIPE/$WHEEL" >"$RECIPE/requirements.txt"
# keep the icon the same one the app shows in its window
rsvg-convert -w 256 -h 256 "$HERE/data/phosphor-photo.svg" -o "$RECIPE/phosphor-photo.png" 2>/dev/null || true

# ---- 3. xcb helper libraries Qt needs (bundled under usr/lib)
EXTRA="$WORK/extra"
mkdir -p "$EXTRA/usr/lib" "$WORK/pkgs/x"
(
    cd "$WORK/pkgs"
    if command -v dnf >/dev/null; then
        # Rocky/RHEL/Fedora names for the same libraries.
        dnf download --help >/dev/null 2>&1 || { echo "needs 'dnf download': sudo dnf install dnf-plugins-core" >&2; exit 1; }
        # Only the distro's own repos: a third-party repo (e.g. Codex's) can stop
        # here on a hidden "import GPG key? [y/N]" prompt. </dev/null so it can
        # never wait for input.
        dnf download --quiet --arch x86_64 --disablerepo='*chatgpt*' --disablerepo='*codex*' \
            --disablerepo='*openai*' xcb-util-cursor xcb-util-wm xcb-util-image xcb-util-keysyms \
            xcb-util-renderutil xcb-util libxkbcommon-x11 </dev/null >/dev/null
        for r in ./*.rpm; do rpm2cpio "$r" | (cd x && cpio -idm --quiet); done
        LIBDIR=x/usr/lib64
    else
        apt-get download libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
            libxcb-render-util0 libxcb-xinerama0 libxcb-xkb1 libxkbcommon-x11-0 >/dev/null
        for d in ./*.deb; do dpkg -x "$d" x; done
        LIBDIR=x/usr/lib/x86_64-linux-gnu
    fi
    cp -a "$LIBDIR"/libxcb-*.so.* "$LIBDIR"/libxkbcommon-x11.so.* "$EXTRA/usr/lib/"
)
ls "$EXTRA/usr/lib" | grep -q libxcb-cursor || { echo "couldn't collect the xcb helper libraries" >&2; exit 1; }

# ---- 4. build
python3 -m pip install --quiet --upgrade python-appimage
# Let appimagetool and the base image run without FUSE (containers, servers).
export APPIMAGE_EXTRACT_AND_RUN=1
# PySide6's wheels are manylinux_2_28, so the base Python must be too (glibc 2.28: RHEL 8+, Debian 10+, Ubuntu 18.10+).
# BASE_IMAGE (optional): a python-appimage base .AppImage already on disk, for machines that can't reach the GitHub API.
BASE=()
[[ -n "${BASE_IMAGE:-}" ]] && BASE=(-b "$BASE_IMAGE")
# --no-packaging: python-appimage only assembles the AppDir. We package it
# ourselves with an explicit file name: newer appimagetool writes
# "Phosphor_Photo-x86_64.AppImage" (underscore) while python-appimage then
# looks for "Phosphor Photo-x86_64.AppImage" and fails.
( cd "$WORK" && python3 -m python_appimage build app -p "$PYVER" -l manylinux_2_28_x86_64 -n phosphor-photo \
    --no-packaging -x "$EXTRA/usr" "${BASE[@]}" -- "$RECIPE" )

APPDIR="$(find "$WORK" -maxdepth 1 -type d -name '*-x86_64' | head -1)"
[[ -d "$APPDIR" ]] || { echo "python-appimage produced no AppDir" >&2; exit 1; }
TOOL="$WORK/appimagetool"
curl -fsSL -o "$TOOL" https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
chmod +x "$TOOL"
FINAL="$HERE/dist/Phosphor-Photo-$VERSION-x86_64.AppImage"
ARCH=x86_64 "$TOOL" --no-appstream "$APPDIR" "$FINAL"
chmod +x "$FINAL"
echo "== built $FINAL ($(du -h "$FINAL" | cut -f1))"
