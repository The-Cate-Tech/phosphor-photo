# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The edit panel: every control, bound to one EditState field.

The panel never owns the state. It reports (field, value) when a control moves, and
the window applies it. begin/end bracket one gesture (a slider drag, a wheel drag) so
the whole gesture is one undo step.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..core import colorspaces
from ..core import lut as lutlib
from ..core.edits import HSL_BANDS, EditState
from . import icons, theme
from .widgets import CurveEditor, HistogramWidget, Section, SliderRow, WheelBox


class EditPanel(QScrollArea):
    edited = Signal(str, object)  # field name, new value
    begin = Signal()  # a gesture starts: remember the state for undo
    end = Signal()  # the gesture finished: commit it as one undo step
    resetGroup = Signal(list)  # field names to put back to default
    autoExposure = Signal()
    status = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMinimumWidth(300)
        self.setMaximumWidth(380)
        self._rows: dict[str, SliderRow] = {}
        self._syncing = False

        host = QWidget()
        self._lay = QVBoxLayout(host)
        self._lay.setContentsMargins(8, 8, 8, 12)
        self._lay.setSpacing(2)
        self.setWidget(host)

        self.histogram = HistogramWidget()
        self._lay.addWidget(self.histogram)
        self._lay.addSpacing(6)

        self._build_input()
        self._build_light()
        self._build_color()
        self._build_hsl()
        self._build_curve()
        self._build_wheels()
        self._build_lut()
        self._build_detail()
        self._build_effects()
        self._lay.addStretch(1)

    # ------------------------------------------------------------------ helpers
    def _section(self, title: str, fields: list[str], expanded: bool = True) -> Section:
        s = Section(title, expanded)
        s.resetRequested.connect(lambda f=fields: self.resetGroup.emit(f))
        self._lay.addWidget(s)
        return s

    def _row(self, section: Section, field: str, label: str, lo, hi, default=0.0, step=1.0, decimals=0, suffix=""):
        r = SliderRow(label, lo, hi, default, step, decimals, suffix)
        r.changed.connect(lambda v, f=field: self._emit(f, v))
        r.pressed.connect(self.begin)
        r.released.connect(self.end)
        section.add(r)
        self._rows[field] = r
        return r

    def _emit(self, field: str, value) -> None:
        if not self._syncing:
            self.edited.emit(field, value)

    # ------------------------------------------------------------------ sections
    def _build_light(self) -> None:
        s = self._section("Light", ["exposure", "contrast", "highlights", "shadows", "whites", "blacks"])
        self._row(s, "exposure", "Exposure", -5, 5, 0, 0.05, 2, " EV")
        self._row(s, "contrast", "Contrast", -100, 100)
        self._row(s, "highlights", "Highlights", -100, 100)
        self._row(s, "shadows", "Shadows", -100, 100)
        self._row(s, "whites", "Whites", -100, 100)
        self._row(s, "blacks", "Blacks", -100, 100)
        b = QPushButton("Auto exposure")
        b.setIcon(icons.icon("ph.magic-wand", theme.LABEL))
        b.setToolTip("Set Exposure so the picture's median sits near a mid-tone. A starting point only.")
        b.clicked.connect(self.autoExposure)
        s.add(b)

    def _build_input(self) -> None:
        s = self._section("Input", ["input_space"], expanded=False)
        self.input_combo = QComboBox()
        for key, label in colorspaces.INPUT_SPACES.items():
            self.input_combo.addItem(label, key)
        self.input_combo.setToolTip(
            "What the file's pixel values mean. Choose V-Log for a photo shot in Panasonic V-Log "
            "(it looks flat and grey); it is converted to ordinary light before you grade it."
        )
        self.input_combo.currentIndexChanged.connect(self._input_picked)
        s.add(self.input_combo)
        hint = QLabel("V-Gamut colours outside sRGB are clipped for now.")
        hint.setObjectName("dim")
        hint.setWordWrap(True)
        s.add(hint)

    def _input_picked(self, _):
        if not self._syncing:
            self.begin.emit()
            self.edited.emit("input_space", self.input_combo.currentData())
            self.end.emit()

    def _build_color(self) -> None:
        s = self._section("Colour", ["temp", "tint", "vibrance", "saturation"])
        self._row(s, "temp", "Temperature (relative)", -100, 100).setToolTip("Cooler ← → warmer. Relative, not Kelvin.")
        self._row(s, "tint", "Tint", -100, 100).setToolTip("Greener ← → magenta")
        self._row(s, "vibrance", "Vibrance", -100, 100)
        self._row(s, "saturation", "Saturation", -100, 100)

    def _build_hsl(self) -> None:
        names = ["hsl_hue", "hsl_sat", "hsl_lum"]
        s = self._section("HSL", names, expanded=False)
        self._hsl_mode = QComboBox()
        self._hsl_mode.addItems(["Hue", "Saturation", "Luminance"])
        s.add(self._hsl_mode)
        self._hsl_rows: dict[str, list[SliderRow]] = {n: [] for n in names}
        self._hsl_box = {}
        for n, mode in zip(names, ("Hue", "Saturation", "Luminance")):
            box = QWidget()
            bl = QVBoxLayout(box)
            bl.setContentsMargins(0, 0, 0, 0)
            bl.setSpacing(0)
            for i, band in enumerate(HSL_BANDS):
                r = SliderRow(band, -100, 100)
                r.changed.connect(lambda v, n=n, i=i: self._emit_band(n, i, v))
                r.pressed.connect(self.begin)
                r.released.connect(self.end)
                bl.addWidget(r)
                self._hsl_rows[n].append(r)
            s.add(box)
            self._hsl_box[mode] = box
        self._hsl_mode.currentTextChanged.connect(self._hsl_show)
        self._hsl_show("Hue")
        self._hsl_values = {n: [0.0] * len(HSL_BANDS) for n in names}

    def _hsl_show(self, mode: str) -> None:
        for m, box in self._hsl_box.items():
            box.setVisible(m == mode)

    def _emit_band(self, name: str, i: int, v: float) -> None:
        if self._syncing:
            return
        vals = list(self._hsl_values[name])
        vals[i] = v
        self._hsl_values[name] = vals
        self.edited.emit(name, vals)

    def _build_curve(self) -> None:
        s = self._section("Tone curve", ["curve"], expanded=False)
        self.curve = CurveEditor()
        self.curve.changed.connect(lambda pts: self._emit("curve", pts))
        self.curve.pressed.connect(self.begin)
        self.curve.released.connect(self.end)
        s.add(self.curve)
        self.curve_section = s

    def _build_wheels(self) -> None:
        s = self._section("Grade (lift · gamma · gain)", ["lift", "gamma", "gain"], expanded=False)
        self.wheels: dict[str, WheelBox] = {}
        for field, title in (("lift", "Lift · shadows"), ("gamma", "Gamma · midtones"), ("gain", "Gain · highlights")):
            w = WheelBox(title)
            w.changed.connect(lambda v, f=field: self._emit(f, v))
            w.pressed.connect(self.begin)
            w.released.connect(self.end)
            s.add(w)
            self.wheels[field] = w

    def _build_lut(self) -> None:
        s = self._section("LUT", ["lut", "lut_strength"], expanded=True)
        self.lut_combo = QComboBox()
        self.lut_combo.currentIndexChanged.connect(self._lut_picked)
        s.add(self.lut_combo)
        row = QWidget()
        hl = QHBoxLayout(row)
        hl.setContentsMargins(0, 0, 0, 0)
        imp = QPushButton("Import .cube…")
        imp.setIcon(icons.icon("ph.upload-simple", theme.LABEL))
        imp.clicked.connect(self._import_lut)
        hl.addWidget(imp)
        s.add(row)
        self._row(s, "lut_strength", "Strength", 0, 100, 100, 1, 0, "%")
        self.refresh_luts()

    def refresh_luts(self, select: str | None = None) -> None:
        cur = select if select is not None else (self.lut_combo.currentData() or "")
        self._syncing = True
        self.lut_combo.clear()
        self.lut_combo.addItem("None", "")
        names = lutlib.list_library()
        for n in names:
            self.lut_combo.addItem(n.removesuffix(".cube"), n)
        if cur and cur not in names:
            self.lut_combo.addItem(f"⚠ {cur} (not in library)", cur)
        i = self.lut_combo.findData(cur)
        self.lut_combo.setCurrentIndex(max(i, 0))
        self._syncing = False

    def _lut_picked(self, _):
        if not self._syncing:
            self.begin.emit()
            self.edited.emit("lut", self.lut_combo.currentData() or "")
            self.end.emit()

    def _import_lut(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Import LUTs", "", "LUTs (*.cube)")
        last = None
        for p in paths:
            try:
                last = lutlib.import_lut(p)
            except (lutlib.LutError, ValueError, OSError) as e:
                self.status.emit(f"Couldn't import {p.rsplit('/', 1)[-1]}: {e}")
        if last:
            self.refresh_luts(select=last)
            self._lut_picked(0)

    def _build_detail(self) -> None:
        s = self._section("Detail", ["sharpen_amount", "sharpen_radius", "clarity", "nr_luma", "nr_chroma"], expanded=False)
        self._row(s, "sharpen_amount", "Sharpen", 0, 150)
        self._row(s, "sharpen_radius", "Radius", 0.5, 3.0, 1.0, 0.1, 1, " px")
        self._row(s, "clarity", "Clarity", -100, 100)
        self._row(s, "nr_luma", "Noise · luminance", 0, 100)
        self._row(s, "nr_chroma", "Noise · colour", 0, 100)
        hint = QLabel("Detail previews are approximate until you zoom to 100%.")
        hint.setObjectName("dim")
        hint.setWordWrap(True)
        s.add(hint)

    def _build_effects(self) -> None:
        s = self._section("Vignette", ["vignette", "vignette_midpoint", "vignette_feather"], expanded=False)
        self._row(s, "vignette", "Amount", -100, 100)
        self._row(s, "vignette_midpoint", "Midpoint", 0, 100, 50)
        self._row(s, "vignette_feather", "Feather", 0, 100, 50)

    # ------------------------------------------------------------------ state -> controls
    def set_state(self, st: EditState) -> None:
        self._syncing = True
        try:
            for f, r in self._rows.items():
                r.set_value(getattr(st, f))
            for n in ("hsl_hue", "hsl_sat", "hsl_lum"):
                vals = list(getattr(st, n))
                self._hsl_values[n] = vals
                for r, v in zip(self._hsl_rows[n], vals):
                    r.set_value(v)
            for f, w in self.wheels.items():
                w.set_value(getattr(st, f))
            self.curve.set_points(st.curve)
            self.input_combo.setCurrentIndex(max(self.input_combo.findData(st.input_space), 0))
        finally:
            self._syncing = False
        self.refresh_luts(select=st.lut)

    def set_histogram(self, h) -> None:
        self.histogram.set_histogram(h)
        self.curve.set_histogram(None if h is None else h[3])
