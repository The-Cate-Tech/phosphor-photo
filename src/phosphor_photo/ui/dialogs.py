# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QSettings, Qt, QThreadPool, Signal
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
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ..core import lut as lutlib
from ..core.export import FORMATS, METADATA, ExportOptions
from . import icons, theme

SIZES = [("Original size", 0), ("4096 px long edge", 4096), ("3000 px", 3000), ("2048 px", 2048), ("1600 px", 1600), ("1080 px", 1080)]


class ExportDialog(QDialog):
    """Export one photo to a file, or (count > 1) many photos into a folder."""

    def __init__(self, parent, default_path: str, count: int = 1):
        super().__init__(parent)
        self._batch = count > 1
        self.setWindowTitle(f"Export {count} photos" if self._batch else "Export")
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
        self.meta = QComboBox()
        for key, label in METADATA.items():
            self.meta.addItem(label, key)
        form.addRow("Camera data", self.meta)
        form.addRow("Into folder" if self._batch else "Save as", prow)
        text = "Exports are sRGB. "
        if self._batch:
            text += "Each photo uses its own edits. Existing files are never replaced. "
        if shutil.which("exiftool") is None:
            text += "Camera data can't be copied, because exiftool isn't installed. On Rocky and RHEL: turn on EPEL, then sudo dnf install perl-Image-ExifTool"
            self.meta.setCurrentIndex(self.meta.findData("none"))
            self.meta.setEnabled(False)
        note = QLabel(text)
        note.setWordWrap(True)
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
        if self._batch:
            return
        suffix = FORMATS[name][0]
        p = Path(self.path.text())
        if p.suffix.lower() not in (suffix, ".jpeg" if jpeg else suffix):
            self.path.setText(str(p.with_suffix(suffix)))

    def _browse(self) -> None:
        if self._batch:
            path = QFileDialog.getExistingDirectory(self, "Export into", self.path.text())
        else:
            path, _ = QFileDialog.getSaveFileName(self, "Export to", self.path.text())
        if path:
            self.path.setText(path)

    def options(self) -> ExportOptions:
        return ExportOptions(
            fmt=self.fmt.currentText(),
            quality=self.quality.value(),
            long_edge=SIZES[self.size.currentIndex()][1],
            subsampling_444=self.s444.isChecked(),
            metadata=self.meta.currentData(),
        )

    def destination(self) -> str:
        return self.path.text().strip()


# ------------------------------------------------------------------ LUT browser
class _ScanSignals(QObject):
    done = Signal(int, list, bool)  # token, paths, truncated


class _ScanJob(QRunnable):
    def __init__(self, token: int, root: str, signals: _ScanSignals):
        super().__init__()
        self.token, self.root, self.signals = token, root, signals

    def run(self) -> None:
        try:
            paths, truncated = lutlib.find_cubes(self.root)
        except OSError:
            paths, truncated = [], False
        self.signals.done.emit(self.token, [str(p) for p in paths], truncated)


def suggested_lut_folders() -> list[str]:
    """Places LUTs usually live, that exist on this machine."""
    home = Path.home()
    cands = [
        home / "LUTs",
        home / "Documents",
        home / "Downloads",
        home / "Pictures",
        Path("/opt/resolve/LUT"),
        home / ".local/share/DaVinciResolve/LUT",
        home / ".local/share/DaVinciResolve/Support/LUT",
        Path("/usr/share/luts"),
    ]
    return [str(p) for p in cands if p.is_dir()]


class LutBrowser(QDialog):
    """Pick a folder, see every .cube under it, filter by name, import the ones you want."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add LUTs")
        self.setMinimumSize(560, 460)
        self.imported: list[str] = []  # library names, in the order imported
        self._settings = QSettings("Cate-Tech", "phosphor-photo")
        self._token = 0
        self._all: list[str] = []
        self._signals = _ScanSignals()
        self._signals.done.connect(self._on_scanned)

        self.folder = QComboBox()
        self.folder.setEditable(True)
        self.folder.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        last = str(self._settings.value("lut_browser_folder", "") or "")
        items = ([last] if last and Path(last).is_dir() else []) + suggested_lut_folders()
        seen: set[str] = set()
        for f in items:
            if f not in seen:
                self.folder.addItem(f)
                seen.add(f)
        if not seen:
            self.folder.addItem(str(Path.home()))
        self.folder.lineEdit().returnPressed.connect(self.scan)
        self.folder.activated.connect(lambda _i: self.scan())
        browse = QPushButton("Browse…")
        browse.setIcon(icons.icon("ph.folder-open", theme.LABEL))
        browse.clicked.connect(self._browse)
        scan = QPushButton("Scan")
        scan.setIcon(icons.icon("ph.magnifying-glass", theme.LABEL))
        scan.clicked.connect(self.scan)
        top = QHBoxLayout()
        top.addWidget(QLabel("Look in"))
        top.addWidget(self.folder, 1)
        top.addWidget(browse)
        top.addWidget(scan)

        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filter by name…")
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(self._refill)

        self.list = QListWidget()
        self.list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.list.itemSelectionChanged.connect(self._update_buttons)
        self.list.itemDoubleClicked.connect(lambda _i: self.import_selected())

        self.info = QLabel("")
        self.info.setObjectName("dim")
        self.info.setWordWrap(True)

        self.btn_import = QPushButton("Add selected")
        self.btn_import.setIcon(icons.icon("ph.plus", theme.LABEL))
        self.btn_import.clicked.connect(self.import_selected)
        self.btn_all = QPushButton("Select all shown")
        self.btn_all.clicked.connect(self.list.selectAll)
        files = QPushButton("Choose files…")
        files.setToolTip("Pick .cube files directly instead of scanning a folder")
        files.clicked.connect(self._choose_files)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        bottom = QHBoxLayout()
        bottom.addWidget(files)
        bottom.addWidget(self.btn_all)
        bottom.addStretch(1)
        bottom.addWidget(close)
        bottom.addWidget(self.btn_import)

        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(self.filter)
        lay.addWidget(self.list, 1)
        lay.addWidget(self.info)
        lay.addLayout(bottom)
        self._update_buttons()
        self.scan()

    # -------------------------------------------------------------- scanning
    def _root(self) -> str:
        return self.folder.currentText().strip()

    def _browse(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Folder to search for LUTs", self._root() or str(Path.home()))
        if d:
            self.folder.setCurrentText(d)
            self.scan()

    def scan(self) -> None:
        root = self._root()
        if not root or not Path(root).is_dir():
            self.info.setText("That folder doesn't exist.")
            return
        self._settings.setValue("lut_browser_folder", root)
        self._token += 1
        self.info.setText("Searching…")
        QThreadPool.globalInstance().start(_ScanJob(self._token, root, self._signals))

    def _on_scanned(self, token: int, paths: list, truncated: bool) -> None:
        if token != self._token:  # an older scan finished late
            return
        self._all = paths
        self._refill()
        if not paths:
            self.info.setText("No .cube files found there. Hidden folders are skipped.")
        elif truncated:
            self.info.setText(f"Found {len(paths)} (stopped at the search limit; narrow the folder).")
        else:
            self.info.setText(f"Found {len(paths)} .cube file{'s' if len(paths) != 1 else ''}.")

    def _refill(self) -> None:
        root = self._root()
        needle = self.filter.text().strip().lower()
        have = set(lutlib.list_library())
        self.list.clear()
        for p in self._all:
            try:
                rel = str(Path(p).relative_to(root))
            except ValueError:
                rel = p
            if needle and needle not in rel.lower():
                continue
            it = QListWidgetItem(rel + ("   (in library)" if Path(p).name in have else ""))
            it.setData(Qt.ItemDataRole.UserRole, p)
            it.setToolTip(p)
            self.list.addItem(it)
        self._update_buttons()

    def _update_buttons(self) -> None:
        n = len(self.list.selectedItems())
        self.btn_import.setEnabled(n > 0)
        self.btn_import.setText(f"Add {n} selected" if n > 1 else "Add selected")
        self.btn_all.setEnabled(self.list.count() > 0)

    # -------------------------------------------------------------- importing
    def _choose_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Choose LUT files", self._root(), "LUTs (*.cube)")
        self._import(paths)

    def import_selected(self) -> None:
        self._import([it.data(Qt.ItemDataRole.UserRole) for it in self.list.selectedItems()])

    def _import(self, paths: list[str]) -> None:
        problems = []
        for p in paths:
            try:
                self.imported.append(lutlib.import_lut(p))
            except (lutlib.LutError, ValueError, OSError) as e:
                problems.append(f"{Path(p).name}: {e}")
        ok = len(paths) - len(problems)
        msg = f"Added {ok}." if ok else ""
        if problems:
            msg += ("  " if msg else "") + "Couldn't add: " + "; ".join(problems[:3])
        if msg:
            self.info.setText(msg)
        self._refill()
