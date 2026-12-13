# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The Phosphor Modern look: the same calm dark palette Phosphor's MODERN theme uses.

Colours are copied from Phosphor's own theme tokens so the family looks like one family.
Everything reads from these module attributes, so a second look is a second dict.
"""

from __future__ import annotations

FONT = '"Inter", "Noto Sans", "Cantarell", "DejaVu Sans", sans-serif'

PANEL_BG = "#0d0f13"
PANEL_FACE = "#171a21"
PANEL_EDGE = "#262b35"
VIEW_BG = "#111318"
INPUT_BG = "#14171d"
STATUS_BG = "#0b0d10"
LABEL = "#c4c9d4"
DIM = "#737b8a"
DISABLED = "#4b515d"
HOVER_FG = "#ffffff"
ACCENT = "#8ab4ff"
SELECT_BG = "#24314a"
BTN = "#1b1f27"
BTN_EDGE = "#2a303b"
RED = "#f26b6b"
GREEN = "#4ade80"
AMBER = "#f2b25c"

# the picture clipping overlay (J key)
CLIP_HIGH = (255, 40, 80)
CLIP_LOW = (30, 110, 255)


def stylesheet() -> str:
    return f"""
* {{ font-family: {FONT}; font-size: 12px; }}
QMainWindow, QDialog, QWidget {{ background: {PANEL_BG}; color: {LABEL}; }}
QToolTip {{ background: {PANEL_FACE}; color: {HOVER_FG}; border: 1px solid {PANEL_EDGE}; padding: 4px; }}

QToolBar {{ background: {STATUS_BG}; border: none; border-bottom: 1px solid {PANEL_EDGE}; spacing: 2px; padding: 3px; }}
QToolBar::separator {{ background: {PANEL_EDGE}; width: 1px; margin: 4px 6px; }}
QToolButton {{ background: transparent; border: 1px solid transparent; border-radius: 5px; padding: 4px 6px; color: {LABEL}; }}
QToolButton:hover {{ background: {BTN}; border-color: {BTN_EDGE}; color: {HOVER_FG}; }}
QToolButton:checked {{ background: {SELECT_BG}; border-color: {ACCENT}; color: {HOVER_FG}; }}
QToolButton:disabled {{ color: {DISABLED}; }}

QMenuBar {{ background: {STATUS_BG}; color: {LABEL}; }}
QMenuBar::item:selected {{ background: {SELECT_BG}; }}
QMenu {{ background: {PANEL_FACE}; border: 1px solid {PANEL_EDGE}; padding: 4px; }}
QMenu::item {{ padding: 5px 22px 5px 12px; border-radius: 4px; }}
QMenu::item:selected {{ background: {SELECT_BG}; color: {HOVER_FG}; }}
QMenu::item:disabled {{ color: {DISABLED}; }}
QMenu::separator {{ height: 1px; background: {PANEL_EDGE}; margin: 4px 6px; }}

QPushButton {{ background: {BTN}; border: 1px solid {BTN_EDGE}; border-radius: 5px; padding: 5px 12px; color: {LABEL}; }}
QPushButton:hover {{ border-color: {ACCENT}; color: {HOVER_FG}; }}
QPushButton:pressed, QPushButton:checked {{ background: {SELECT_BG}; border-color: {ACCENT}; }}
QPushButton:disabled {{ color: {DISABLED}; border-color: {PANEL_EDGE}; }}
QPushButton#primary {{ background: {SELECT_BG}; border-color: {ACCENT}; color: {HOVER_FG}; }}
QPushButton#flat {{ background: transparent; border: none; padding: 2px 6px; color: {DIM}; }}
QPushButton#flat:hover {{ color: {HOVER_FG}; }}

QComboBox, QSpinBox, QLineEdit {{ background: {INPUT_BG}; border: 1px solid {BTN_EDGE}; border-radius: 5px; padding: 4px 8px; color: {HOVER_FG}; selection-background-color: {SELECT_BG}; }}
QComboBox:hover, QLineEdit:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 18px; }}
QComboBox QAbstractItemView {{ background: {PANEL_FACE}; border: 1px solid {PANEL_EDGE}; selection-background-color: {SELECT_BG}; outline: 0; }}

QCheckBox {{ spacing: 7px; }}
QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {BTN_EDGE}; border-radius: 3px; background: {INPUT_BG}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}

QSlider::groove:horizontal {{ height: 3px; background: {PANEL_EDGE}; border-radius: 1px; }}
QSlider::sub-page:horizontal {{ background: {SELECT_BG}; border-radius: 1px; }}
QSlider::handle:horizontal {{ background: {ACCENT}; width: 11px; height: 11px; margin: -4px 0; border-radius: 6px; }}
QSlider::handle:horizontal:hover {{ background: {HOVER_FG}; }}
QSlider:disabled::handle:horizontal {{ background: {DISABLED}; }}

QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: {PANEL_BG}; width: 9px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {PANEL_EDGE}; min-height: 24px; border-radius: 4px; }}
QScrollBar::handle:vertical:hover {{ background: {BTN_EDGE}; }}
QScrollBar:horizontal {{ background: {PANEL_BG}; height: 9px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {PANEL_EDGE}; min-width: 24px; border-radius: 4px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}

QListWidget {{ background: {STATUS_BG}; border: none; border-top: 1px solid {PANEL_EDGE}; outline: 0; }}
QListWidget::item {{ border: 2px solid transparent; border-radius: 5px; padding: 2px; color: {DIM}; }}
QListWidget::item:selected {{ background: {SELECT_BG}; border-color: {ACCENT}; color: {HOVER_FG}; }}
QListWidget::item:hover {{ background: {PANEL_FACE}; }}

QStatusBar {{ background: {STATUS_BG}; color: {DIM}; border-top: 1px solid {PANEL_EDGE}; }}
QStatusBar::item {{ border: none; }}
QGraphicsView {{ background: {VIEW_BG}; border: none; }}
QFrame#sectionHeader {{ background: {PANEL_FACE}; border: 1px solid {PANEL_EDGE}; border-radius: 4px; }}
QLabel#sectionTitle {{ color: {LABEL}; font-size: 10px; font-weight: 700; letter-spacing: 1px; background: transparent; }}
QLabel#value {{ color: {HOVER_FG}; background: transparent; }}
QLabel#dim {{ color: {DIM}; background: transparent; }}
QSplitter::handle {{ background: {PANEL_EDGE}; }}
"""
