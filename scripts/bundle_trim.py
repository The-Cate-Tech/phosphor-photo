# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Remove what Phosphor Photo never loads from its bundled Python (from Phosphor Calculator).

    python3 bundle_trim.py --python PYTHON_FOLDER    a whole bundled Python (RPM, AppImage)

Less inside means a smaller download, less code that could hold a bug, and fewer licences to
honour. The Qt modules the app imports stay, with the plugins a Linux desktop needs and every Qt
library those link to, followed through the ELF NEEDED entries. The build then runs --check
to prove nothing it needs went missing.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

PY = "python3.12"
BINDINGS = {"QtCore", "QtGui", "QtWidgets", "QtSvg"}  # what the app imports
PLUGIN_DIRS = {"platforms", "platformthemes", "platforminputcontexts", "imageformats",
               "iconengines", "xcbglintegrations", "wayland-decoration-client",
               "wayland-graphics-integration-client", "wayland-shell-integration"}
DROP_PLUGINS = {  # inside the kept plugin folders: other display systems and formats not used
    "platforms": ("libqeglfs.so", "libqlinuxfb.so", "libqminimalegl.so", "libqvkkhrdisplay.so",
                  "libqvnc.so"),
    "platforminputcontexts": ("libqtvirtualkeyboardplugin.so",),   # needs Qt Quick
    "imageformats": ("libqpdf.so", "libqicns.so", "libqtga.so", "libqtiff.so", "libqwbmp.so",
                     "libqwebp.so"),
}
# Python's own optional parts that nothing here imports. Their licences (Tcl/Tk, Berkeley DB,
# ncurses, libedit, SQLite) go with them.
PY_EXT_DROP = ("_crypt", "_tkinter", "_dbm", "_curses", "_curses_panel", "readline", "_gdbm",
               "_test", "xxlimited", "_xxtestfuzz", "_ctypes_test", "_sqlite3")
PY_LIB_DROP = ("test", "idlelib", "tkinter", "turtledemo", "ensurepip", "lib2to3",
               "turtle.py", "sqlite3")


def needed(path: Path) -> list[str]:
    out = subprocess.run(["readelf", "-d", str(path)], capture_output=True, text=True,
                         check=False).stdout
    return [ln.split("[", 1)[1].split("]", 1)[0] for ln in out.splitlines() if "(NEEDED)" in ln]


def rm(p: Path) -> int:
    if p.is_symlink() or p.is_file():
        n = p.lstat().st_size
        p.unlink()
        return n
    if p.is_dir():
        n = sum(f.lstat().st_size for f in p.rglob("*") if f.is_file() or f.is_symlink())
        shutil.rmtree(p)
        return n
    return 0


def trim_python(py: Path) -> int:
    lib, freed = py / "lib" / PY, 0
    for name in PY_LIB_DROP:
        freed += rm(lib / name)
    for ext in PY_EXT_DROP:
        for f in (lib / "lib-dynload").glob(f"{ext}.cpython-*.so"):
            freed += rm(f)
    for pattern in ("lib/itcl*", "lib/thread*", "lib/tcl*", "lib/tk*", "lib/libtcl*", "lib/libtk*", "lib/libncurses*", "lib/libpanel*",
                    "lib/libform*", "lib/libmenu*", "share", "include",
                    "lib/pkgconfig", "bin/pip*", "bin/idle*", "bin/pydoc*", f"lib/{PY}/site-packages/pip*",
                    "bin/f2py*", "bin/numpy-config*", "bin/pyside6*"):
        for p in list(py.glob(pattern)):
            freed += rm(p)
    for so in py.glob("lib/libpython3.*.so.*"):         # debug symbols: nobody can use them here
        before = so.stat().st_size
        subprocess.run(["strip", "--strip-debug", str(so)], check=True)
        freed += before - so.stat().st_size
    return freed


def trim_packages(sp: Path) -> int:
    freed = 0
    # NumPy's own test suite, and what is only for compiling against it
    for d in [d for d in (sp / "numpy").rglob("*") if d.is_dir() and d.name == "tests"]:
        freed += rm(d)
    for name in ("_core/include", "_core/lib", "f2py", "random/lib"):
        freed += rm(sp / "numpy" / name)
    for f in list((sp / "numpy").rglob("*.pyi")) + list((sp / "numpy").rglob("*.a")):
        freed += rm(f)
    freed += rm(sp / "bin") + rm(sp / "share")
    for d in list(sp.rglob("__pycache__")):
        freed += rm(d)

    ps, qt = sp / "PySide6", sp / "PySide6" / "Qt"
    for so in ps.glob("Qt*.abi3.so"):
        if so.name.split(".")[0] not in BINDINGS:
            freed += rm(so)
    for f in ps.glob("*.pyi"):
        freed += rm(f)
    for name in ("doc", "lib", "include", "typesystems", "glue", "scripts", "examples"):
        freed += rm(ps / name)
    for f in ps.glob("libpyside6qml*"):
        freed += rm(f)
    for f in list(ps.iterdir()):  # developer tools (designer, uic, ...) at the top of PySide6
        if f.is_file() and f.suffix == "" and f.stat().st_mode & 0o111:
            freed += rm(f)
    for name in ("qml", "libexec", "metatypes", "resources", "translations"):
        freed += rm(qt / name)
    plugins = qt / "plugins"
    for folder in list(plugins.iterdir()):
        if folder.name not in PLUGIN_DIRS:
            freed += rm(folder)
    for sub, files in DROP_PLUGINS.items():
        for fname in files:
            freed += rm(plugins / sub / fname)

    have = {p.name: p for p in (qt / "lib").iterdir()}
    keep: set[str] = set()
    todo = [r for r in list(ps.glob("*.so*")) + list(plugins.rglob("*.so")) if r.is_file()]
    while todo:
        for dep in needed(todo.pop()):
            if dep in have and dep not in keep:
                keep.add(dep)
                todo.append(have[dep].resolve())
    if not keep:
        raise SystemExit("trim: no Qt libraries found to keep. Is readelf (binutils) installed?")
    for name, p in have.items():
        if name not in keep and p.resolve().name not in keep and not name.startswith("libxcb-cursor"):
            freed += rm(p)
    print("trim: Qt libraries kept: " + " ".join(sorted(k.split(".so")[0] for k in keep)))
    return freed


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "--python":
        freed = trim_python(Path(argv[2])) + trim_packages(Path(argv[2]) / "lib" / PY / "site-packages")
    else:
        print(__doc__, file=sys.stderr)
        return 2
    print(f"trim: freed {freed / 2**20:.0f} MiB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
