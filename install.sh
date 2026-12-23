#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
#
# Installs Phosphor Photo for the current user: its own virtual environment, a launcher in
# ~/.local/bin, a menu entry and an icon. Never uses sudo and never touches system Python.
#
#   ./install.sh              install or upgrade
#   ./install.sh --uninstall  remove everything it installed (not your photos, edits or LUTs)

set -euo pipefail

ID=io.github.the_cate_tech.PhosphorPhoto

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PREFIX="${XDG_DATA_HOME:-$HOME/.local/share}/phosphor-photo"
VENV="$PREFIX/venv"
BIN="$HOME/.local/bin"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"

say() { printf '\033[1m%s\033[0m\n' "$*"; }
warn() { printf '\033[33m%s\033[0m\n' "$*" >&2; }
die() { printf '\033[31m%s\033[0m\n' "$*" >&2; exit 1; }

if [[ "${1:-}" == "--uninstall" ]]; then
    rm -rf "$VENV" "$BIN/phosphor-photo" "$APPS/phosphor-photo.desktop" "$ICONS/phosphor-photo.svg" \
        "$APPS/$ID.desktop" "$ICONS/$ID.svg"
    command -v update-desktop-database >/dev/null && update-desktop-database "$APPS" 2>/dev/null || true
    say "Removed. Your LUT library ($PREFIX/luts) and your .phph edit files were left alone."
    exit 0
fi

if rpm -q phosphor-photo >/dev/null 2>&1; then
    die "The Phosphor Photo RPM is installed and updates by itself. A copy in your home folder would hide it, so nothing was done."
fi

# ---- Python
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
        PY="$c"
        break
    fi
done
[[ -n "$PY" ]] || die "Python 3.10 or newer is required (found none). On Rocky/RHEL/Fedora: sudo dnf install python3"
"$PY" -c 'import venv, ensurepip' 2>/dev/null || die "Python's venv module is missing. Debian/Ubuntu: sudo apt install python3-venv"
say "Using $($PY --version) at $(command -v "$PY")"

# ---- system libraries Qt's X11/Wayland plugins want (checked, never installed for you)
missing=()
have_lib() { ldconfig -p 2>/dev/null | grep -q "$1"; }
have_lib "libxcb-cursor.so.0" || missing+=("libxcb-cursor")
have_lib "libxkbcommon-x11.so.0" || missing+=("libxkbcommon-x11")
have_lib "libEGL.so.1" || missing+=("libEGL")
have_lib "libfontconfig.so.1" || missing+=("fontconfig")
if ((${#missing[@]})); then
    warn "Qt may not start: these system libraries were not found: ${missing[*]}"
    if command -v dnf >/dev/null; then
        warn "  sudo dnf install xcb-util-cursor libxkbcommon-x11 mesa-libEGL fontconfig"
    elif command -v apt >/dev/null; then
        warn "  sudo apt install libxcb-cursor0 libxkbcommon-x11-0 libegl1 fontconfig"
    elif command -v pacman >/dev/null; then
        warn "  sudo pacman -S xcb-util-cursor libxkbcommon-x11 libglvnd fontconfig"
    fi
    warn "Installing anyway. Run it once; if it fails to start, install the above and run it again."
fi

# ---- environment and package
say "Creating $VENV"
"$PY" -m venv "$VENV"
"$VENV/bin/python" -m pip install --quiet --upgrade pip
say "Installing Phosphor Photo and its dependencies (downloads from PyPI)"
"$VENV/bin/python" -m pip install --quiet --upgrade "$HERE"

# ---- launcher, menu entry, icon
mkdir -p "$BIN" "$APPS" "$ICONS"
cat >"$BIN/phosphor-photo" <<EOF
#!/usr/bin/env bash
exec "$VENV/bin/phosphor-photo" "\$@"
EOF
chmod +x "$BIN/phosphor-photo"
install -m 644 "$HERE/data/phosphor-photo.svg" "$ICONS/$ID.svg"
rm -f "$APPS/phosphor-photo.desktop" "$ICONS/phosphor-photo.svg"  # names used before 0.2
sed "s|^Exec=.*|Exec=$BIN/phosphor-photo %F|" "$HERE/data/$ID.desktop" >"$APPS/$ID.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database "$APPS" 2>/dev/null || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor" 2>/dev/null || true

case ":$PATH:" in
    *":$BIN:"*) ;;
    *) warn "$BIN is not on your PATH. Add it, or launch from the menu." ;;
esac
command -v exiftool >/dev/null || warn "Optional: install exiftool so exports keep the camera's EXIF (sudo dnf install perl-Image-ExifTool)."

say "Done. Start it from your menu, or run:  phosphor-photo ~/Pictures"
