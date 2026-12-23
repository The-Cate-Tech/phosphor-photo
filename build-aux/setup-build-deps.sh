#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
# What building the packages needs. Everything is in Rocky's own BaseOS and AppStream.
set -euo pipefail
command -v dnf >/dev/null || { echo "This script knows dnf only (Rocky, RHEL, Alma, Fedora)."; exit 0; }
want=(python3 python3-pip git curl tar xz binutils gcc-c++ cmake make rpm-build desktop-file-utils libappstream-glib
      xcb-util-cursor libxkbcommon libxkbcommon-x11 mesa-libEGL libglvnd-glx fontconfig dbus-libs)
missing=(); for p in "${want[@]}"; do rpm -q --whatprovides "$p" >/dev/null 2>&1 || missing+=("$p"); done
[ ${#missing[@]} -eq 0 ] || sudo dnf install -y "${missing[@]}"
