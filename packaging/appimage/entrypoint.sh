#! /bin/bash
# Runs inside the AppImage. Qt's X11 plugin needs a few xcb helper libraries that many
# distros don't install by default; the build script bundles them under usr/lib.
export LD_LIBRARY_PATH="${APPDIR}/usr/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
{{ python-executable }} -m phosphor_photo "$@"
