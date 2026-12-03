# SPDX-License-Identifier: GPL-3.0-or-later
"""The tiles at the top of the window (owner, 02-12-2026): a symbol of the controller's buttons beside the tile's
name, and a short line on what it does under them, as the suite's front-page tiles are drawn. A tile is a button:
a click, Enter or Space does its action, and a tile with a menu opens it under itself.

The symbols are drawn, not typed: a font draws its geometric shapes and its multiplication sign at sizes of their own,
and the owner wants all four as big as the tile's name (03-12-2026)."""

from __future__ import annotations

from PyQt6.QtCore import QEvent, QPointF, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QMenu, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from .style import MUTED, TEXT, label

TILE_MIN_WIDTH, TILE_HEIGHT = 200, 112
NAME_PX = 22                    # the name's font size; the symbol is as high
LINE_PX = 15                    # the short line under them
# The controller's face buttons, as PS5 Controller Manager draws them
TRIANGLE, CIRCLE, CROSS, SQUARE = "#3dbf9c", "#e8505b", "#6f9fe8", "#e48fc0"


class Symbol(QWidget):
    """One of the controller's four symbols, drawn in a square as high as the tile's name."""

    def __init__(self, symbol: str, colour: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.symbol, self.colour = symbol, colour
        self.setFixedSize(NAME_PX, NAME_PX)

    def text(self) -> str:
        return self.symbol

    def set_colour(self, colour: str) -> None:
        self.colour = colour
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802  (Qt's name)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width = NAME_PX * 0.24
        painter.setPen(QPen(QColor(self.colour), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                            Qt.PenJoinStyle.RoundJoin))
        box = QRectF(self.rect()).adjusted(width / 2 + 1, width / 2 + 1, -width / 2 - 1, -width / 2 - 1)
        if self.symbol == "△":
            painter.drawPolygon(QPolygonF([QPointF(box.center().x(), box.top()), box.bottomRight(),
                                           box.bottomLeft()]))
        elif self.symbol == "○":
            painter.drawEllipse(box)
        elif self.symbol == "×":
            painter.drawLine(box.topLeft(), box.bottomRight())
            painter.drawLine(box.topRight(), box.bottomLeft())
        else:
            painter.drawRect(box)
        painter.end()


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
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(2)
        top = QHBoxLayout()
        top.setSpacing(10)
        self.colour = colour
        self.symbol = Symbol(symbol, colour)
        self.name = QLabel(name)
        self._paint_labels()
        self.line = label(text, muted=True, wrap=True)
        self.line.setStyleSheet(f"font-size:{LINE_PX}px;")
        for widget in (self.symbol, self.name, self.line):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        top.addWidget(self.symbol, 0, Qt.AlignmentFlag.AlignVCenter)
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
        self.symbol.set_colour(self.colour if on else MUTED)
        self.name.setStyleSheet(f"color:{TEXT if on else MUTED}; font-size:{NAME_PX}px; font-weight:800;")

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
