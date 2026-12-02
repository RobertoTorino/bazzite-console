# SPDX-License-Identifier: GPL-3.0-or-later
"""The tiles at the top of the window (owner, 02-12-2026): a symbol of the controller's buttons beside the tile's
name, and a short line on what it does under them, as the suite's front-page tiles are drawn. A tile is a button:
a click, Enter or Space does its action, and a tile with a menu opens it under itself.

The symbols are characters every common font has (the geometric shapes, the multiplication sign):
the Dingbats and the emoji fall back to another font, which a Qt platform without font fallback draws as boxes."""

from __future__ import annotations

from PyQt6.QtCore import QEvent, QSize, Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from .style import MUTED, TEXT, label

TILE_MIN_WIDTH, TILE_HEIGHT = 200, 96
# The controller's face buttons, as PS5 Controller Manager draws them
TRIANGLE, CIRCLE, CROSS, SQUARE = "#3dbf9c", "#e8505b", "#6f9fe8", "#e48fc0"


class Tile(QPushButton):
    def __init__(self, symbol: str, colour: str, name: str, text: str, tooltip: str = "",
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.setProperty("tile", True)
        self.setFixedHeight(TILE_HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setToolTip(tooltip)
        self.tile_menu: QMenu | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(10)
        self.colour = colour
        self.symbol = QLabel(symbol)
        self.name = QLabel(name)
        self._paint_labels()
        self.line = label(text, muted=True, wrap=True)
        self.line.setStyleSheet("font-size:12px;")
        for widget in (self.symbol, self.name, self.line):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        top.addWidget(self.symbol)
        top.addWidget(self.name, 1)
        layout.addLayout(top)
        layout.addWidget(self.line)
        layout.addStretch(1)
        self.setAccessibleName(name)
        self.clicked.connect(self._open_menu)

    def _paint_labels(self) -> None:
        """The symbol in its color and the name in the text's, both muted while the tile is off, as a disabled
        button's text is."""
        on = self.isEnabled()
        self.symbol.setStyleSheet(f"color:{self.colour if on else MUTED}; font-size:24px; font-weight:900;")
        self.name.setStyleSheet(f"color:{TEXT if on else MUTED}; font-size:15px; font-weight:800;")

    def changeEvent(self, event) -> None:  # noqa: N802  (Qt's name)
        if event.type() == QEvent.Type.EnabledChange:
            self._paint_labels()
        super().changeEvent(event)

    def text(self) -> str:  # noqa: D102  (the name, as a button's text)
        return self.name.text()

    def setText(self, text: str) -> None:  # noqa: N802  (as QPushButton's)
        self.name.setText(text)
        self.setAccessibleName(text)

    def set_line(self, text: str) -> None:
        self.line.setText(text)

    def set_tile_menu(self, menu: QMenu) -> None:
        """A menu that opens under the tile on a click (QPushButton's own menu would draw an arrow on the tile)."""
        self.tile_menu = menu

    def _open_menu(self) -> None:
        if self.tile_menu is not None:
            self.tile_menu.popup(self.mapToGlobal(self.rect().bottomLeft()))

    def minimumSizeHint(self) -> QSize:  # noqa: N802  (Qt's name)
        """A button's own hint knows only its text; the tile's comes from its layout: the name on one line."""
        return self.layout().minimumSize().expandedTo(QSize(TILE_MIN_WIDTH, TILE_HEIGHT))
