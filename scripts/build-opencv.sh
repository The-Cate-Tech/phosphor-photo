#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
# Compile the small OpenCV this app needs: resizing, blurs, colour conversion, and PNG and TIFF.
#   scripts/build-opencv.sh PYTHON_FOLDER     (the bundled Python, with NumPy already in it)
#
# Why not the wheel from PyPI: it carries FFmpeg, an expired OpenSSL and Intel's closed-source IPP,
# none of which this app uses, and IPP's terms don't sit with the GPL.
set -euo pipefail
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
. "$SRC/scripts/pins.sh"
PYDIR="$(cd "$1" && pwd)"
W="$(mktemp -d -t phosphor-photo-opencv.XXXXXX)"; trap 'rm -rf "${W:?}"' EXIT
tar xJf "$SRC/vendor/opencv-$CV-small.tar.xz" -C "$W"
# rpmbuild's own flags (LTO among them) make this many times slower; ENABLE_HARDENING sets the safe ones
unset CFLAGS CXXFLAGS LDFLAGS FFLAGS
off=(); for o in WITH_{ADE,AVIF,CLP,EIGEN,FFMPEG,FLATBUFFERS,GSTREAMER,GTK,IMGCODEC_GIF,IPP,ITT,JASPER,JPEG,LAPACK,OBSENSOR,OPENCL,OPENEXR,OPENJPEG,PROTOBUF,QUIRC,V4L,VA,WAYLAND,WEBP,1394} \
    BUILD_{TESTS,PERF_TESTS,EXAMPLES,DOCS,JAVA,opencv_apps,opencv_python2,ITT} OPENCV_GENERATE_PKGCONFIG INSTALL_C_EXAMPLES; do off+=("-D$o=OFF"); done
cmake -S "$W/opencv-$CV" -B "$W/build" -G "Unix Makefiles" -Wno-dev \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$W/out" -DBUILD_SHARED_LIBS=OFF -DENABLE_HARDENING=ON \
    -DCMAKE_MODULE_LINKER_FLAGS="-Wl,--exclude-libs,ALL" \
    -DBUILD_LIST=core,imgproc,imgcodecs,python3 -DBUILD_opencv_python3=ON -DOPENCV_SKIP_PYTHON_LOADER=ON \
    -DBUILD_ZLIB=ON -DBUILD_PNG=ON -DBUILD_TIFF=ON -DWITH_PNG=ON -DWITH_TIFF=ON -DWITH_SPNG=OFF \
    -DPYTHON3_EXECUTABLE="$PYDIR/bin/python3" -DPYTHON3_INCLUDE_DIR="$PYDIR/include/python$PY" \
    -DPYTHON3_LIBRARY="$PYDIR/lib/libpython$PY.so" \
    -DPYTHON3_NUMPY_INCLUDE_DIRS="$("$PYDIR/bin/python3" -I -c 'import numpy; print(numpy.get_include())')" \
    -DPYTHON3_PACKAGES_PATH=py "${off[@]}" >"$W/cmake.log" 2>&1 || { grep -A12 "CMake Error" "$W/cmake.log" | head -60; die "OpenCV's cmake failed"; }
grep -E "To be built|Media I/O|ZLib|PNG|TIFF|IPP|FFMPEG|3rdparty dep" "$W/cmake.log" || true
make -C "$W/build" -j"$(nproc)" opencv_python3 >"$W/make.log" 2>&1 || { tail -40 "$W/make.log"; die "OpenCV didn't compile"; }
so="$(find "$W/build/lib" -name 'cv2*.so' | head -1)"
[ -n "$so" ] || die "OpenCV built no cv2 module"
strip --strip-unneeded "$so"
cp "$so" "$PYDIR/lib/python$PY/site-packages/"
say "OpenCV $CV: $(du -h "$so" | cut -f1)"
