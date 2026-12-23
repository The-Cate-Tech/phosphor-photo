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
    QDoubleSpinBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..core import colorspaces, lenses
from ..core import lut as lutlib
from ..core.crop import RATIOS
from ..core.edits import ANGLE_MAX, CROP_FIELDS, HSL_BANDS, LENS_FIELDS, SQUEEZE_MAX, EditState
from ..core.pipeline import SQUEEZE_PRESETS
from . import icons, theme
from .dialogs import LutBrowser
from .widgets import CurveEditor, HistogramWidget, Section, SliderRow, WheelBox


class EditPanel(QScrollArea):
    edited = Signal(str, object)  # field name, new value
    begin = Signal()  # a gesture starts: remember the state for undo
    end = Signal()  # the gesture finished: commit it as one undo step
    resetGroup = Signal(list)  # field names to put back to default
    autoExposure = Signal()
    status = Signal(str)
    measureLens = Signal()  # draw a ring on the picture to find the squeeze
    cropMode = Signal(bool)  # open or close the crop frame
    cropRatio = Signal(str)  # a key of core.crop.RATIOS
    cropTurn = Signal()  # swap the frame between landscape and portrait
    levelLine = Signal()  # draw a line that should be level
    applyLens = Signal()  # copy this photo's anamorphic setting to the other selected photos

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMinimumWidth(300)
        self.setMaximumWidth(380)
        self._rows: dict[str, SliderRow] = {}
        self._syncing = False
        self._lens_name = ""

        host = QWidget()
        self._lay = QVBoxLayout(host)
        self._lay.setContentsMargins(8, 8, 8, 12)
        self._lay.setSpacing(2)
        self.setWidget(host)

        self.histogram = HistogramWidget()
        self._lay.addWidget(self.histogram)
        self._lay.addSpacing(6)

        self._build_crop()
        self._build_input()
        self._build_anamorphic()
        self._build_light()
        self._build_color()
        self._build_hsl()
        self._build_curve()
        self._build_wheels()
        self._build_lut()
        self._build_detail()
        self._build_effects()
        self._fill_lenses()
        self._sync_lens()
        self._lay.addStretch(1)
        for c in host.findChildren(QComboBox):  # long item names must not widen the panel
            c.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            c.setMinimumContentsLength(8)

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

    def _build_crop(self) -> None:
        s = self._section("Crop and straighten", list(CROP_FIELDS))
        row = QHBoxLayout()
        self.crop_btn = QPushButton("Crop")
        self.crop_btn.setIcon(icons.icon("ph.crop", theme.LABEL))
        self.crop_btn.setCheckable(True)
        self.crop_btn.setToolTip("Show the crop frame (C). Enter keeps it, Esc puts it back.")
        self.crop_btn.toggled.connect(self._crop_toggled)
        self.ratio_combo = QComboBox()
        for key, label, _v in RATIOS:
            self.ratio_combo.addItem(label, key)
        self.ratio_combo.setToolTip("The shape the frame keeps")
        self.ratio_combo.activated.connect(lambda _i: self.cropRatio.emit(self.ratio_combo.currentData()))
        turn = QPushButton()
        turn.setIcon(icons.icon("ph.device-rotate", theme.LABEL))
        turn.setToolTip("Swap the frame between landscape and portrait")
        turn.setFixedWidth(34)
        turn.clicked.connect(self.cropTurn)
        row.addWidget(self.crop_btn)
        row.addWidget(self.ratio_combo, 1)
        row.addWidget(turn)
        s.add(row)
        self._row(s, "angle", "Straighten", -ANGLE_MAX, ANGLE_MAX, 0, 0.05, 2, "°")
        b = QPushButton("Level from a line…")
        b.setIcon(icons.icon("ph.line-segment", theme.LABEL))
        b.setToolTip("Draw along a horizon, a table edge or a wall, and the picture is turned to match. Esc cancels.")
        b.clicked.connect(self.levelLine)
        s.add(b)

    def _crop_toggled(self, on: bool) -> None:
        self.crop_btn.setText("Done" if on else "Crop")
        if not self._syncing:
            self.cropMode.emit(on)

    def show_crop_mode(self, on: bool) -> None:
        was, self._syncing = self._syncing, True
        self.crop_btn.setChecked(on)
        self._syncing = was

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

    def _build_anamorphic(self) -> None:
        s = self._section("Anamorphic", list(LENS_FIELDS), expanded=False)

        s.add(QLabel("Lens"))
        self.lens_combo = QComboBox()
        self.lens_combo.setMaxVisibleItems(24)
        self.lens_combo.setToolTip("Pick a lens to get a starting squeeze, then slide or measure to fine-tune it.")
        self.lens_combo.activated.connect(self._lens_picked)
        s.add(self.lens_combo)

        row = self._row(s, "squeeze", "Squeeze", 1.0, SQUEEZE_MAX, 1.0, 0.005, 3, "×")
        self.squeeze_spin = QDoubleSpinBox()
        self.squeeze_spin.setRange(1.0, SQUEEZE_MAX)
        self.squeeze_spin.setDecimals(3)
        self.squeeze_spin.setSingleStep(0.005)
        self.squeeze_spin.setSuffix("×")
        self.squeeze_spin.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        self.squeeze_spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.squeeze_spin.setFixedWidth(74)
        self.squeeze_spin.setKeyboardTracking(False)
        self.squeeze_spin.setToolTip("Type an exact squeeze (1.000 = off)")
        self.squeeze_spin.valueChanged.connect(self._squeeze_typed)
        row.use_entry(self.squeeze_spin)
        row.changed.connect(self._squeeze_slid)

        self.measure_btn = QPushButton("Measure from something round…")
        self.measure_btn.setIcon(icons.icon("ph.circle-dashed", theme.LABEL))
        self.measure_btn.setToolTip(
            "Drag a ring round a wheel, plate, clock or ball that faces the camera.\n"
            "The squeeze is set so it comes out round. Esc cancels."
        )
        self.measure_btn.clicked.connect(self.measureLens)
        s.add(self.measure_btn)

        self.lens_note = QLabel("")
        self.lens_note.setObjectName("dim")
        self.lens_note.setWordWrap(True)
        s.add(self.lens_note)

        mine = QHBoxLayout()
        self.save_lens_btn = QPushButton("Save as my lens…")
        self.save_lens_btn.setToolTip("Remember this squeeze and sensor area under a name")
        self.save_lens_btn.clicked.connect(self._save_lens)
        self.forget_lens_btn = QPushButton("Forget")
        self.forget_lens_btn.setToolTip("Remove this lens from My lenses. Photos keep their squeeze.")
        self.forget_lens_btn.clicked.connect(self._forget_lens)
        mine.addWidget(self.save_lens_btn, 1)
        mine.addWidget(self.forget_lens_btn)
        s.add(mine)

        s.add(QLabel("Sensor area"))
        self.format_combo = QComboBox()
        self.format_combo.addItem("Full frame", "ff")
        self.format_combo.addItem("S35 lens, full-frame photo (crop)", "s35_crop")
        self.format_combo.addItem("S35 / APS-C photo (in-camera crop)", "s35_native")
        self.format_combo.setToolTip(
            "Full frame: use the whole picture.\n"
            "S35 on full frame: an S35 lens shot in full-frame mode vignettes; this keeps the centre "
            "S35 area (the same 1.5× crop as the camera's APS-C mode).\n"
            "Cropped in camera: the file is already S35-sized, nothing is cut."
        )
        self.format_combo.currentIndexChanged.connect(lambda _i: self._lens_emit("ana_format", self.format_combo.currentData()))
        s.add(self.format_combo)

        s.add(QLabel("Desqueeze by"))
        self.fit_combo = QComboBox()
        self.fit_combo.addItem("Stretching (keeps all detail)", "width")
        self.fit_combo.addItem("Shrinking the other side", "height")
        self.fit_combo.currentIndexChanged.connect(lambda _i: self._lens_emit("ana_fit", self.fit_combo.currentData()))
        s.add(self.fit_combo)

        s.add(QLabel("Squeezed side"))
        self.axis_combo = QComboBox()
        self.axis_combo.addItem("Automatic (long side)", "auto")
        self.axis_combo.addItem("Horizontal", "horizontal")
        self.axis_combo.addItem("Vertical", "vertical")
        self.axis_combo.setToolTip(
            "Automatic is right for normal and sideways (portrait) shots straight from the camera.\n"
            "Choose by hand if the photo was already cropped, or the lens was mounted turned."
        )
        self.axis_combo.currentIndexChanged.connect(lambda _i: self._lens_emit("ana_axis", self.axis_combo.currentData()))
        s.add(self.axis_combo)

        self.lens_info = QLabel("")
        self.lens_info.setObjectName("dim")
        self.lens_info.setWordWrap(True)
        s.add(self.lens_info)

        b = QPushButton("Apply to selected photos")
        b.setIcon(icons.icon("ph.copy", theme.LABEL))
        b.setToolTip("Give the other photos selected in the filmstrip this same lens setting (their grading is left alone)")
        b.clicked.connect(self.applyLens)
        s.add(b)

    def _lens_emit(self, field: str, value) -> None:
        if not self._syncing:
            self.begin.emit()
            self.edited.emit(field, value)
            self.end.emit()

    # ---- lens list. Item data: "off", "x:<factor>", "lens:<name>" or "custom"
    def _fill_lenses(self) -> None:
        c = self.lens_combo
        c.clear()
        c.addItem("Off (ordinary lens)", "off")

        def heading(text: str) -> None:
            c.addItem(f"───  {text}  ───", "heading")
            c.model().item(c.count() - 1).setEnabled(False)

        mine = lenses.my_lenses()
        if mine:
            heading("My lenses")
            for x in mine:
                c.addItem(f"{x.name}  ({x.squeeze:g}×)", f"lens:{x.name}")
        heading("Sirui")
        for x in lenses.BUILT_IN:
            c.addItem(x.name, f"lens:{x.name}")
        heading("By squeeze")
        for f in SQUEEZE_PRESETS:
            c.addItem(f"{f:g}×", f"x:{f:g}")
        c.addItem("Custom", "custom")

    def _sync_lens(self) -> None:
        """Make the list, note and buttons agree with the current name and squeeze."""
        name, sq = self._lens_name, self.squeeze_spin.value()
        i = self.lens_combo.findData(f"lens:{name}") if name else -1
        if i < 0:
            i = self.lens_combo.findData("off" if sq <= 1.0 else f"x:{sq:g}")
        if i < 0:
            i = self.lens_combo.findData("custom")
        self.lens_combo.setCurrentIndex(i)
        lens = lenses.find(name)
        note = lens.note if lens else ""
        if lens and abs(lens.squeeze - sq) > 1e-6:
            note = f"Adjusted from {lens.squeeze:g}×. " + note
        self.lens_note.setText(note)
        self.lens_note.setVisible(bool(note))
        self.save_lens_btn.setEnabled(sq > 1.0)
        self.forget_lens_btn.setVisible(any(x.name == name for x in lenses.my_lenses()))

    def _emit_lens(self, **values) -> None:
        """Several lens fields as one undo step."""
        if self._syncing:
            return
        self.begin.emit()
        for f, v in values.items():
            self.edited.emit(f, v)
        self.end.emit()

    def _show_squeeze(self, v: float) -> None:
        was, self._syncing = self._syncing, True
        self.squeeze_spin.setValue(v)
        self._rows["squeeze"].set_value(v)
        self._syncing = was

    def _lens_picked(self, _i=0) -> None:
        key = self.lens_combo.currentData() or "custom"
        if key == "custom":
            self.squeeze_spin.setFocus()
            self.squeeze_spin.selectAll()
            return
        fmt = self.format_combo.currentData()
        if key == "off":
            name, sq = "", 1.0
            fmt = "ff" if fmt == "s35_crop" else fmt
        elif key.startswith("x:"):
            name, sq = "", float(key[2:])
        else:
            lens = lenses.find(key[5:])
            if lens is None:
                return
            name, sq = lens.name, lens.squeeze
            if fmt != "s35_native":  # a photo already cropped in camera stays that way
                fmt = lens.ana_format
        self._lens_name = name
        self._show_squeeze(sq)
        was, self._syncing = self._syncing, True
        self.format_combo.setCurrentIndex(max(self.format_combo.findData(fmt), 0))
        self._syncing = was
        self._sync_lens()
        self._emit_lens(lens=name, squeeze=sq, ana_format=fmt)

    def _squeeze_typed(self, v: float) -> None:
        if self._syncing:
            return
        self._show_squeeze(v)
        self._sync_lens()
        self._emit_lens(squeeze=round(float(v), 3))

    def _squeeze_slid(self, v: float) -> None:
        if self._syncing:
            return
        was, self._syncing = self._syncing, True
        self.squeeze_spin.setValue(v)
        self._syncing = was
        self._sync_lens()

    def set_measured(self, v: float) -> None:
        self._squeeze_typed(v)

    def _save_lens(self) -> None:
        old = self._lens_name if self.forget_lens_btn.isVisibleTo(self) else ""
        name, ok = QInputDialog.getText(self, "Save as my lens", "Name for this lens:", text=old)
        if ok:
            self.save_lens_as(name)

    def save_lens_as(self, name: str) -> None:
        try:
            lens = lenses.save_lens(name, self.squeeze_spin.value(), self.format_combo.currentData())
        except (ValueError, OSError) as e:
            self.status.emit(f"Couldn't save the lens: {e}")
            return
        self._lens_name = lens.name
        self._fill_lenses()
        self._sync_lens()
        self._emit_lens(lens=lens.name)
        self.status.emit(f"Saved {lens.name} at {lens.squeeze:g}×.")

    def _forget_lens(self) -> None:
        name = self._lens_name
        try:
            lenses.forget_lens(name)
        except OSError as e:
            self.status.emit(f"Couldn't forget the lens: {e}")
            return
        self._lens_name = ""
        self._fill_lenses()
        self._sync_lens()
        self._emit_lens(lens="")
        self.status.emit(f"Forgot {name}. This photo keeps its squeeze.")

    def set_lens_info(self, text: str) -> None:
        self.lens_info.setText(text)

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
        s = self._section("Grade wheels", ["lift", "gamma", "gain"], expanded=False)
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
        imp = QPushButton("Add LUT…")
        imp.setIcon(icons.icon("ph.plus", theme.ACCENT))
        imp.setToolTip("Search a folder for .cube files and add them to your library")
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
        dlg = LutBrowser(self)
        dlg.exec()
        if dlg.imported:
            self.refresh_luts(select=dlg.imported[-1])
            self._lut_picked(0)
            self.status.emit(f"Added {len(dlg.imported)} LUT{'s' if len(dlg.imported) != 1 else ''}.")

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
            self.ratio_combo.setCurrentIndex(max(self.ratio_combo.findData(st.crop_ratio), 0))
            self.squeeze_spin.setValue(st.squeeze)
            self._lens_name = st.lens
            self._sync_lens()
            self.format_combo.setCurrentIndex(max(self.format_combo.findData(st.ana_format), 0))
            self.fit_combo.setCurrentIndex(max(self.fit_combo.findData(st.ana_fit), 0))
            self.axis_combo.setCurrentIndex(max(self.axis_combo.findData(st.ana_axis), 0))
        finally:
            self._syncing = False
        self.refresh_luts(select=st.lut)

    def set_histogram(self, h) -> None:
        self.histogram.set_histogram(h)
        self.curve.set_histogram(None if h is None else h[3])
