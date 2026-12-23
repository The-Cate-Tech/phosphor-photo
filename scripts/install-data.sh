#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
# The menu entry, store listing and icons, the same in every package:
#   scripts/install-data.sh SHARE_FOLDER      (for example /usr/share)
set -euo pipefail
[ $# -eq 1 ] || { echo "usage: scripts/install-data.sh SHARE_FOLDER" >&2; exit 2; }
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
. "$SRC/scripts/pins.sh"
install -Dm644 "$SRC/data/$ID.desktop" "$1/applications/$ID.desktop"
install -Dm644 "$SRC/data/$ID.metainfo.xml" "$1/metainfo/$ID.metainfo.xml"
install -Dm644 "$SRC/data/phosphor-photo.svg" "$1/icons/hicolor/scalable/apps/$ID.svg"
for s in 64 128 256 512; do
    install -Dm644 "$SRC/data/icons/phosphor-photo-$s.png" "$1/icons/hicolor/${s}x${s}/apps/$ID.png"
done
