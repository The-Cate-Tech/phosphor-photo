#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
# dist/phosphor-photo-VERSION.tar.gz          the source
# dist/phosphor-photo-VERSION-vendored.tar    the same plus vendor/, so the RPM builds with no
#                                             network (not compressed: vendor/ already is)
set -euo pipefail
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
. "$SRC/scripts/pins.sh"
N="$APP-$(app_version "$SRC")"
bash "$SRC/scripts/fetch-vendor.sh"
mkdir -p "$SRC/dist"
[ -z "$(git -C "$SRC" status --porcelain)" ] || echo "Note: changes that are not committed are not in the tarballs." >&2
git -C "$SRC" archive --format=tar --prefix="$N/" HEAD | gzip -9n > "$SRC/dist/$N.tar.gz"
T="$SRC/dist/$N-vendored.tar"
git -C "$SRC" archive --format=tar --prefix="$N/" -o "$T" HEAD
tar rf "$T" -C "$SRC" --owner=0 --group=0 --transform "s,^vendor,$N/vendor," vendor
say "dist/$N.tar.gz ($(du -h "$SRC/dist/$N.tar.gz" | cut -f1)) and dist/$N-vendored.tar ($(du -h "$T" | cut -f1))"
