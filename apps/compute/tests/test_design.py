# SPDX-License-Identifier: GPL-3.0-or-later
"""CU Unlock's trial design (owner, 02-12-2026): black with silver text in the window and in the share window."""

from __future__ import annotations

from PyQt6.QtGui import QPalette

from cu_bisect import design, share


def test_black_and_silver(qapp):
    assert (design.BLACK.window, design.BLACK.text) == ("#000000", "#c0c0c0")
    assert design.OUTLINE == share.TEXT
    before = qapp.palette(), qapp.styleSheet()
    design.apply_theme(qapp, design.HOVER_STYLESHEET)
    palette = qapp.palette()
    qapp.setPalette(before[0])
    qapp.setStyleSheet(before[1])
    assert palette.color(QPalette.ColorRole.Window).name() == "#000000"
    assert palette.color(QPalette.ColorRole.WindowText).name() == "#c0c0c0"
    assert "#1a1a1a" in design.surface_style()


def test_share_window_takes_the_colors(tmp_path):
    share.write_widget(tmp_path / "ps5-cu-unlock-results-ps5-1.json", tmp_path)
    qml = (tmp_path / "plasma" / "plasmoids" / share.WIDGET_ID / "contents" / "ui" / "main.qml").read_text()
    assert f'color: "{share.WINDOW}"' in qml
    assert f'color: "{share.TEXT}"' in qml
    assert "PlasmaComponents.Button" not in qml
