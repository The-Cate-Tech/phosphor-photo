# shellcheck shell=bash disable=SC2034
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
# Versions and SHA-256 hashes of what the RPM and the AppImage carry. The Python packages are
# pinned in packaging/bundle-requirements.txt. Python and Qt are the same ones Phosphor
# Calculator uses: change them in both.
APP=phosphor-photo
ID=io.github.the_cate_tech.PhosphorPhoto
PY="3.12"
PY_FULL="3.12.16"
PBS_RELEASE="20261211"
PBS_SHA_INSTALL="cd959f38722c05b785b263c2514ef9fae32ee0f216de415986e673d6af73dda7"
QT_VERSION="6.12.1"
PBS_URL="https://github.com/astral-sh/python-build-standalone/releases/download/$PBS_RELEASE"
PY_INSTALL="cpython-$PY_FULL+$PBS_RELEASE-x86_64-unknown-linux-gnu-install_only.tar.gz"
CV="4.14.0"
CV_URL="https://github.com/opencv/opencv/archive/refs/tags/$CV.tar.gz"
CV_SHA="ee8fb9b30eb60850431b4656447080e3737b56e45719c92b67f245950609f86e"
app_version() { sed -n 's/^__version__ = "\(.*\)"/\1/p' "$1/src/phosphor_photo/__init__.py"; }
say() { printf '\033[1;32m==>\033[0m %s\n' "$*"; }
die() { printf '\033[1;31m%s\033[0m\n' "$*" >&2; exit 1; }
