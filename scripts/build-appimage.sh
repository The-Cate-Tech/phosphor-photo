#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
# Build dist/Phosphor-Photo-VERSION-x86_64.AppImage from vendor/ (fetched first if missing).
# It carries the same folder as the RPM. Needs what build-bundle.sh needs, plus xcb-util-cursor
# and curl. APPIMAGETOOL=/path uses a tool you already have.
set -euo pipefail
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
. "$SRC/scripts/pins.sh"
VERSION="$(app_version "$SRC")"
NAME="Phosphor-Photo-$VERSION-x86_64.AppImage"
mkdir -p "$SRC/dist"
WORK="$(mktemp -d -t phosphor-photo-appimage.XXXXXX)"; trap 'rm -rf "${WORK:?}"' EXIT
A="$WORK/AppDir"; mkdir -p "$A/usr/lib"
[ -d "$SRC/vendor/wheels" ] || bash "$SRC/scripts/fetch-vendor.sh"
BUNDLE_XCB_CURSOR=1 bash "$SRC/scripts/build-bundle.sh" "$A/usr/lib/$APP"
cat > "$A/AppRun" <<'SH'
#!/bin/sh
exec "$(dirname "$(readlink -f "$0")")/usr/lib/phosphor-photo/bin/phosphor-photo" "$@"
SH
chmod 755 "$A/AppRun"
bash "$SRC/scripts/install-data.sh" "$A/usr/share"
{ cat "$SRC/data/$ID.desktop"; echo "X-AppImage-Version=$VERSION"; } > "$A/$ID.desktop"
cp "$SRC/data/icons/phosphor-photo-256.png" "$A/$ID.png"
ln -s "$ID.png" "$A/.DirIcon"
if [ -n "${APPIMAGETOOL:-}" ]; then cp "$APPIMAGETOOL" "$WORK/tool"; else
    curl -fsSL --retry 3 -o "$WORK/tool" \
        https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
fi
chmod 755 "$WORK/tool"
( cd "$SRC/dist" && APPIMAGE_EXTRACT_AND_RUN=1 ARCH=x86_64 "$WORK/tool" --no-appstream --comp zstd "$A" "$NAME" )
say "dist/$NAME ($(du -h "$SRC/dist/$NAME" | cut -f1))"
