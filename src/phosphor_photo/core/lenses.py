# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Anamorphic lenses: a short built-in list, and the user's own measured ones.

The number printed on a lens is a label, not a measurement. Where someone has published a
measured value we start there and say so; otherwise we start at the label. Either way it's a
starting point for the slider. Sources are in docs/LENSES.md.
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from .edits import ANA_FORMATS, SQUEEZE_MAX

NAME_MAX = 80


@dataclass(frozen=True)
class Lens:
    name: str
    squeeze: float
    ana_format: str = "ff"  # "ff" lens, or "s35_crop" for a lens that only covers S35
    note: str = ""


BUILT_IN = (
    Lens("Sirui S35 1.33× (24 / 35 / 50 / 75)", 1.33, "s35_crop",
         "Labelled 1.33×. Reported to fall to about 1.25× at closest focus."),
    Lens("Sirui S35 1.33×, shot up close", 1.25, "s35_crop",
         "About 1.25× at closest focus, 1.33× further away. In between, slide or measure."),
    Lens("Sirui S35 autofocus 1.33× (20 / 40)", 1.33, "s35_crop", "Label value. No measurement found."),
    Lens("Sirui Astra AF 1.33× (50 / 75 / 100)", 1.33, "ff", "Sirui says the squeeze is constant."),
    Lens("Sirui IronStar 1.5×", 1.5, "ff", "Label value. No measurement found."),
    Lens("Sirui Saturn / Venus 35 mm", 1.575, "ff", "Labelled 1.6×. Reported as about 1.575×."),
    Lens("Sirui Saturn / Venus 1.6× (50 and longer)", 1.6, "ff", "Label value. No measurement found."),
    Lens("Sirui Venus 135 mm", 1.8, "ff", "Labelled 1.8×. Reported as consistent."),
)  # fmt: skip


def measured_squeeze(width: float, height: float, current: float, vertical: bool) -> float:
    """The squeeze that would make a width x height ellipse on screen into a circle.

    `current` is the squeeze already applied; `vertical` is whether the squeezed side is the
    vertical one as shown on screen."""
    if width <= 0 or height <= 0:
        raise ValueError("empty measurement")
    ratio = width / height if vertical else height / width
    return round(max(current, 1.0) * ratio, 3)


# ------------------------------------------------------------------ the user's own lenses
def _file() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return Path(base) / "phosphor-photo" / "lenses.json"


def my_lenses() -> list[Lens]:
    """Saved lenses, sorted by name. A missing or damaged file is an empty list, and a damaged
    entry is skipped, so a bad file can't stop the app opening."""
    try:
        data = json.loads(_file().read_text(encoding="utf-8"))
        entries = data["lenses"]
        if not isinstance(entries, list):
            return []
    except (OSError, ValueError, KeyError, TypeError):
        return []
    out: dict[str, Lens] = {}
    for e in entries:
        try:
            name, sq, fmt = str(e["name"]).strip()[:NAME_MAX], float(e["squeeze"]), e.get("ana_format", "ff")
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        if name and math.isfinite(sq) and 1.0 <= sq <= SQUEEZE_MAX and fmt in ANA_FORMATS:
            out[name] = Lens(name, round(sq, 3), fmt)
    return sorted(out.values(), key=lambda x: x.name.lower())


def _write(lenses: list[Lens]) -> None:
    f = _file()
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".json.tmp")
    rows = [{k: v for k, v in asdict(x).items() if k != "note"} for x in lenses]
    tmp.write_text(json.dumps({"version": 1, "lenses": rows}, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, f)


def save_lens(name: str, squeeze: float, ana_format: str) -> Lens:
    """Add a lens, or update the one with the same name."""
    name = name.strip()[:NAME_MAX]
    if not name:
        raise ValueError("the lens needs a name")
    if any(x.name == name for x in BUILT_IN):
        raise ValueError("that name is already in the built-in list")
    lens = Lens(name, round(float(squeeze), 3), ana_format)
    _write([x for x in my_lenses() if x.name != name] + [lens])
    return lens


def forget_lens(name: str) -> None:
    _write([x for x in my_lenses() if x.name != name])


def find(name: str) -> Lens | None:
    return next((x for x in [*my_lenses(), *BUILT_IN] if x.name == name), None) if name else None
