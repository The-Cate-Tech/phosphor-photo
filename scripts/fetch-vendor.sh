#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
# Download everything the RPM and the AppImage carry into vendor/, checked by SHA-256. This is the
# only step that uses the network; scripts/build-bundle.sh then works offline. Files that are
# already there and correct are kept.
set -euo pipefail
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
. "$SRC/scripts/pins.sh"
V="$SRC/vendor"; mkdir -p "$V/wheels"
W="$(mktemp -d)"; trap 'rm -rf "${W:?}"' EXIT
get() { # URL SHA256 FILE
    curl -fsSL --retry 3 -o "$W/part" "$1"
    echo "$2  $W/part" | sha256sum -c --quiet - || die "checksum mismatch: $1"
    mv "$W/part" "$3"
}
if ! { [ -f "$V/$PY_INSTALL" ] && echo "$PBS_SHA_INSTALL  $V/$PY_INSTALL" | sha256sum -c --quiet - 2>/dev/null; }; then
    say "CPython $PY_FULL (python-build-standalone $PBS_RELEASE)"
    get "$PBS_URL/${PY_INSTALL//+/%2B}" "$PBS_SHA_INSTALL" "$V/$PY_INSTALL"
fi
if [ ! -f "$V/opencv-$CV-small.tar.xz" ]; then
    say "OpenCV $CV source, without the parts we don't build"
    get "$CV_URL" "$CV_SHA" "$W/cv.tar.gz"
    tar xzf "$W/cv.tar.gz" -C "$W"
    ( cd "$W/opencv-$CV"
      rm -rf apps data samples doc
      for d in modules/*; do case "${d#modules/}" in core|imgproc|imgcodecs|python|CMakeLists.txt) ;; *) rm -rf "$d" ;; esac; done
      rm -rf modules/*/test modules/*/perf modules/*/misc/{java,objc,js}
      mkdir -p doc data modules/python/test   # CMake wants to find these, empty will do
      touch {doc,data,modules/python/test}/CMakeLists.txt
      for d in ffmpeg openexr protobuf libwebp openjpeg libjpeg libjpeg-turbo libjasper libspng flatbuffers ippicv; do rm -rf "3rdparty/$d"; done )
    tar -C "$W" --sort=name --owner=0 --group=0 -cJf "$V/opencv-$CV-small.tar.xz" "opencv-$CV"
fi
say "Python packages (pinned, hash-checked)"
python3 -m pip download --quiet --disable-pip-version-check --no-deps --only-binary=:all: --require-hashes \
    --python-version "$PY" --implementation cp --abi cp312 --abi abi3 --abi none \
    --platform manylinux_2_34_x86_64 --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 --platform any \
    -r "$SRC/packaging/bundle-requirements.txt" -d "$V/wheels"
say "vendor/ is ready ($(du -sh "$V" | cut -f1)). Everything after this works offline."
