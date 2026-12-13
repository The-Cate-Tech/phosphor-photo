# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Reading and applying .cube LUTs (1D and 3D), plus the on-disk LUT library.

.cube is the format DaVinci Resolve, Adobe and most LUT packs use. In a 3D .cube the red
index runs fastest, then green, then blue, so the table reshapes to [blue][green][red].
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

import numpy as np


class LutError(ValueError):
    pass


@dataclass
class Lut:
    name: str
    kind: str  # "3d" or "1d"
    size: int
    table: np.ndarray  # 3d: (N,N,N,3) as [b][g][r]; 1d: (N,3)
    domain_min: np.ndarray
    domain_max: np.ndarray


def parse_cube(text: str, name: str = "lut") -> Lut:
    size3 = size1 = None
    dmin = np.zeros(3, np.float32)
    dmax = np.ones(3, np.float32)
    rows: list[list[float]] = []
    title = name
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        head = line.split(None, 1)[0].upper()
        if head == "TITLE":
            title = line.split(None, 1)[1].strip().strip('"') if " " in line else name
        elif head == "LUT_3D_SIZE":
            size3 = int(line.split()[1])
        elif head == "LUT_1D_SIZE":
            size1 = int(line.split()[1])
        elif head == "DOMAIN_MIN":
            dmin = np.array([float(v) for v in line.split()[1:4]], np.float32)
        elif head == "DOMAIN_MAX":
            dmax = np.array([float(v) for v in line.split()[1:4]], np.float32)
        elif head in ("LUT_3D_INPUT_RANGE", "LUT_1D_INPUT_RANGE"):
            lo, hi = (float(v) for v in line.split()[1:3])
            dmin = np.full(3, lo, np.float32)
            dmax = np.full(3, hi, np.float32)
        elif head[0].isalpha():
            continue  # unknown keyword: ignore rather than fail on vendor extras
        else:
            parts = line.split()
            if len(parts) < 3:
                raise LutError(f"bad data line: {line!r}")
            rows.append([float(parts[0]), float(parts[1]), float(parts[2])])
    if size3 and size1:
        raise LutError("a .cube file can't be both 1D and 3D here")
    data = np.asarray(rows, np.float32)
    if size3:
        if data.shape[0] != size3**3:
            raise LutError(f"expected {size3**3} entries, found {data.shape[0]}")
        table = data.reshape(size3, size3, size3, 3)
        return Lut(title, "3d", size3, table, dmin, dmax)
    if size1:
        if data.shape[0] != size1:
            raise LutError(f"expected {size1} entries, found {data.shape[0]}")
        return Lut(title, "1d", size1, data, dmin, dmax)
    raise LutError("no LUT_3D_SIZE or LUT_1D_SIZE")


def load_cube(path: str | os.PathLike) -> Lut:
    p = Path(path)
    return parse_cube(p.read_text(encoding="utf-8", errors="replace"), p.stem)


def identity_lut(size: int = 17) -> Lut:
    g = np.linspace(0, 1, size, dtype=np.float32)
    b, gg, r = np.meshgrid(g, g, g, indexing="ij")
    table = np.stack([r, gg, b], axis=-1)
    return Lut("identity", "3d", size, table, np.zeros(3, np.float32), np.ones(3, np.float32))


def write_cube(lut: Lut, path: str | os.PathLike) -> None:
    lines = [f'TITLE "{lut.name}"']
    if lut.kind == "3d":
        lines.append(f"LUT_3D_SIZE {lut.size}")
        flat = lut.table.reshape(-1, 3)
    else:
        lines.append(f"LUT_1D_SIZE {lut.size}")
        flat = lut.table
    lines.append("DOMAIN_MIN " + " ".join(f"{v:.6f}" for v in lut.domain_min))
    lines.append("DOMAIN_MAX " + " ".join(f"{v:.6f}" for v in lut.domain_max))
    lines += [" ".join(f"{v:.6f}" for v in row) for row in flat]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


_CHUNK = 1 << 19  # pixels per chunk: keeps temporary arrays small and in cache


def _planes(lut: Lut) -> list[np.ndarray]:
    """The 3D table as three flat, contiguous per-channel arrays, so a corner lookup is one
    fast 1-D gather. Cached on the Lut object."""
    planes = getattr(lut, "_planes", None)
    if planes is None:
        flat = lut.table.reshape(-1, 3)
        planes = [np.ascontiguousarray(flat[:, c]) for c in range(3)]
        lut._planes = planes  # type: ignore[attr-defined]
    return planes


def _apply_3d(px: np.ndarray, lut: Lut) -> np.ndarray:
    """Trilinear interpolation. px is (n,3) in [0,1]."""
    n = lut.size
    pos = px * np.float32(n - 1)
    i0 = np.minimum(pos.astype(np.int32), n - 2)  # pos >= 0, so truncation is floor
    f = pos - i0
    base = (i0[:, 2] * n + i0[:, 1]) * n + i0[:, 0]
    fr, fg, fb = f[:, 0], f[:, 1], f[:, 2]
    out = np.empty_like(px)
    n2 = n * n
    for c, plane in enumerate(_planes(lut)):
        t = plane.take
        c00 = t(base)
        c00 += (t(base + 1) - c00) * fr
        c01 = t(base + n)
        c01 += (t(base + (n + 1)) - c01) * fr
        c10 = t(base + n2)
        c10 += (t(base + (n2 + 1)) - c10) * fr
        c11 = t(base + (n2 + n))
        c11 += (t(base + (n2 + n + 1)) - c11) * fr
        c00 += (c01 - c00) * fg
        c10 += (c11 - c10) * fg
        c00 += (c10 - c00) * fb
        out[:, c] = c00
    return out


def apply_lut(img: np.ndarray, lut: Lut) -> np.ndarray:
    """Apply a LUT to a float32 (H,W,3) image whose values are display-referred in [0,1].
    Out-of-range input is clamped to the LUT's domain. 3D uses trilinear interpolation."""
    h, w, _ = img.shape
    flat = np.ascontiguousarray(img, dtype=np.float32).reshape(-1, 3)
    out = np.empty_like(flat)
    span = np.maximum(lut.domain_max - lut.domain_min, 1e-9).astype(np.float32)
    dmin = lut.domain_min.astype(np.float32)
    for start in range(0, flat.shape[0], _CHUNK):
        px = (flat[start : start + _CHUNK] - dmin) / span
        np.clip(px, 0.0, 1.0, out=px)
        if lut.kind == "1d":
            pos = px * (lut.size - 1)
            i0 = pos.astype(np.int32)
            i1 = np.minimum(i0 + 1, lut.size - 1)
            f = pos - i0
            res = np.empty_like(px)
            for c in range(3):
                res[:, c] = lut.table[i0[:, c], c] * (1 - f[:, c]) + lut.table[i1[:, c], c] * f[:, c]
        else:
            res = _apply_3d(px, lut)
        out[start : start + _CHUNK] = res
    return out.reshape(h, w, 3)


# ------------------------------------------------------------------ the LUT library
def library_dir() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    d = Path(base) / "phosphor-photo" / "luts"
    d.mkdir(parents=True, exist_ok=True)
    return d


def list_library() -> list[str]:
    return sorted(p.name for p in library_dir().glob("*.cube"))


def find_cubes(root: str | os.PathLike, max_files: int = 5000, max_dirs: int = 20000, max_depth: int = 8):
    """Look for .cube files under `root`. Returns (paths, truncated).

    Hidden folders (starting with '.') and symlinked folders are skipped, and the walk stops at
    the limits so pointing it at your whole home folder can't hang the app."""
    root = Path(root)
    found: list[Path] = []
    dirs = 0
    truncated = False
    base_depth = len(root.parts)
    for cur, subdirs, files in os.walk(root, followlinks=False):
        dirs += 1
        depth = len(Path(cur).parts) - base_depth
        subdirs[:] = sorted(d for d in subdirs if not d.startswith(".")) if depth < max_depth else []
        for f in sorted(files):
            if f.lower().endswith(".cube") and not f.startswith("."):
                found.append(Path(cur) / f)
                if len(found) >= max_files:
                    return found, True
        if dirs >= max_dirs:
            truncated = True
            break
    return found, truncated


def import_lut(src: str | os.PathLike) -> str:
    """Validate a .cube file, copy it into the library and return its library name."""
    load_cube(src)  # raises LutError / ValueError if it can't be used
    dest = library_dir() / Path(src).name
    if Path(src).resolve() != dest.resolve():
        shutil.copyfile(src, dest)
    return dest.name


_cache: dict[tuple, Lut] = {}


def get_lut(name: str) -> Lut | None:
    """Fetch a library LUT by name (cached on file mtime). None if missing or unreadable."""
    if not name:
        return None
    # the name comes from a sidecar file, so never let it walk out of the library folder
    if Path(name).name != name:
        return None
    path = library_dir() / name
    try:
        key = (str(path), path.stat().st_mtime_ns)
    except OSError:
        return None
    if key not in _cache:
        try:
            _cache[key] = load_cube(path)
        except (LutError, ValueError, OSError):
            return None
    return _cache[key]
