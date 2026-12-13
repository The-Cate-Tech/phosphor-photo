# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QWidget,
)

from ..core.export import FORMATS, ExportOptions

SIZES = [("Original size", 0), ("4096 px long edge", 4096), ("3000 px", 3000), ("2048 px", 2048), ("1600 px", 1600), ("1080 px", 1080)]


class ExportDialog(QDialog):
    def __init__(self, parent, default_path: str):
        super().__init__(parent)
        self.setWindowTitle("Export")
        self.setMinimumWidth(460)
        self.fmt = QComboBox()
        self.fmt.addItems(list(FORMATS))
        self.quality = QSlider(Qt.Orientation.Horizontal)
        self.quality.setRange(50, 100)
        self.quality.setValue(95)
        self.q_label = QLabel("95")
        self.quality.valueChanged.connect(lambda v: self.q_label.setText(str(v)))
        self.s444 = QCheckBox("Full colour resolution (4:4:4)")
        self.s444.setChecked(True)
        self.size = QComboBox()
        for label, _ in SIZES:
            self.size.addItem(label)
        self.path = QLineEdit(default_path)
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)
        prow = QWidget()
        pl = QHBoxLayout(prow)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.addWidget(self.path, 1)
        pl.addWidget(browse)
        qrow = QWidget()
        ql = QHBoxLayout(qrow)
        ql.setContentsMargins(0, 0, 0, 0)
        ql.addWidget(self.quality, 1)
        ql.addWidget(self.q_label)
        form = QFormLayout(self)
        form.addRow("Format", self.fmt)
        form.addRow("Quality", qrow)
        form.addRow("", self.s444)
        form.addRow("Size", self.size)
        form.addRow("Save as", prow)
        note = QLabel("Exports are sRGB. Metadata is copied if exiftool is installed.")
        note.setObjectName("dim")
        form.addRow("", note)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        ok = bb.addButton("Export", QDialogButtonBox.ButtonRole.AcceptRole)
        ok.setObjectName("primary")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)
        self.fmt.currentTextChanged.connect(self._fmt_changed)
        self._fmt_changed(self.fmt.currentText())

    def _fmt_changed(self, name: str) -> None:
        jpeg = name == "JPEG"
        self.quality.setEnabled(jpeg)
        self.s444.setEnabled(jpeg)
        suffix = FORMATS[name][0]
        p = Path(self.path.text())
        if p.suffix.lower() not in (suffix, ".jpeg" if jpeg else suffix):
            self.path.setText(str(p.with_suffix(suffix)))

    def _browse(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export to", self.path.text())
        if path:
            self.path.setText(path)

    def options(self) -> ExportOptions:
        return ExportOptions(
            fmt=self.fmt.currentText(),
            quality=self.quality.value(),
            long_edge=SIZES[self.size.currentIndex()][1],
            subsampling_444=self.s444.isChecked(),
        )

    def destination(self) -> str:
        return self.path.text().strip()
