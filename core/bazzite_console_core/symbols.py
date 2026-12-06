# SPDX-License-Identifier: GPL-3.0-or-later
"""Round symbols for an app's title row, in PS5 CU Unlock's look (owner, 03-12-2026): a circle in the window's
color, a thin ring (#333333 in a dark theme, the edge's color in a light one), silver under the mouse and with the
focus, and a sign in the middle, 28 px. Core's RoundSymbol (widgets.py) draws them, every app's info, refresh and
share symbols too (owner, 05-12-2026). This module adds the drawn signs. The emulator managers show their states with them in place of words (owner, 04-12-2026). A state symbol takes one
color while all is well and another otherwise (gaming.py: the blue and the orange). An info symbol opens its text
on a click, as core's InfoButton does. Each sign is drawn to the same square in the ring's center, so a letter and a
drawing are one size and centered alike. The drawings are the portal's glyphs (install, globe, Steam) on the same
64 x 64 grid, and a gamepad of their kind."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

from .theme import RING, ring  # noqa: F401 (the ring's color, kept here for the managers)
from .widgets import InfoButton, outline
from .widgets import RoundSymbol as _RoundSymbol

GRID = 64                       # the drawings' grid, as the portal's glyphs


def _line(painter: QPainter, *points: tuple[float, float]) -> None:
    painter.drawPolyline(QPolygonF([QPointF(x, y) for x, y in points]))


def install(painter: QPainter, colour: QColor) -> None:
    """An arrow down into a tray: installed."""
    _line(painter, (32, 8), (32, 40))
    _line(painter, (19, 27), (32, 40), (45, 27))
    _line(painter, (10, 40), (10, 54), (54, 54), (54, 40))


def gamepad(painter: QPainter, colour: QColor) -> None:
    """A gamepad: its body, a cross on the left and two buttons on the right: a controller."""
    painter.drawRoundedRect(QRectF(6, 18, 52, 26), 13, 13)
    _line(painter, (14, 31), (24, 31))
    _line(painter, (19, 26), (19, 36))
    painter.drawPoint(QPointF(42, 28))
    painter.drawPoint(QPointF(48, 34))


def globe(painter: QPainter, colour: QColor) -> None:
    """A globe: an online service (shadNet, RPCN)."""
    pen = painter.pen()
    pen.setWidthF(5)
    painter.setPen(pen)
    painter.drawEllipse(QRectF(12, 12, 40, 40))
    painter.drawEllipse(QRectF(24, 12, 16, 40))
    _line(painter, (12, 32), (52, 32))


def steam(painter: QPainter, colour: QColor) -> None:
    """Steam: a disc with a piston's rod cut out of it, a large ring at its head and a small one at its foot."""
    painter.setBrush(colour)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(QPointF(32, 32), 27, 27)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
    cut = QPen(colour, 4.5)
    cut.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(cut)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(QPointF(41, 25), 9.5, 9.5)          # the head: a ring
    cut.setWidthF(9)
    painter.setPen(cut)
    _line(painter, (33, 33), (21, 41))                      # the rod
    cut.setWidthF(4.5)
    painter.setPen(cut)
    painter.drawEllipse(QPointF(18, 42), 6, 6)              # the foot


Drawing = Callable[[QPainter, QColor], None]


class RoundSymbol(_RoundSymbol):
    """Core's round symbol with a *drawing* for its sign, or its text as a letter when it has none."""

    def __init__(self, tooltip: str = "", drawing: Drawing | None = None, parent: QWidget | None = None):
        super().__init__(tooltip, parent)
        self.drawing = drawing

    def draw_sign(self, painter: QPainter, centre: QPointF, side: float, colour: QColor) -> None:
        if self.drawing is not None:
            self.draw_drawing(painter, centre, side, colour)
        else:
            self.draw_letter(painter, centre, side, colour)

    def draw_drawing(self, painter: QPainter, centre: QPointF, side: float, colour: QColor) -> None:
        """The drawing, from its 64 x 64 grid, scaled to *side* and centered on *center*. Drawn on an image of its
        own first, so a cut (Steam's rod) takes out the sign only, not the circle under it."""
        pixels = max(1, round(side * max(1.0, self.devicePixelRatioF())))
        image = QImage(pixels, pixels, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        sign = QPainter(image)
        sign.setRenderHint(QPainter.RenderHint.Antialiasing)
        sign.scale(pixels / GRID, pixels / GRID)
        pen = QPen(colour, 6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        sign.setPen(pen)
        self.drawing(sign, colour)
        sign.end()
        painter.drawImage(QRectF(centre.x() - side / 2, centre.y() - side / 2, side, side), image)


class StateSymbol(RoundSymbol):
    """A state as a symbol (owner, 04-12-2026: in place of a word such as Steam): the sign in *good* while the
    kind is ok and in *bad* otherwise. The same set_status(), text() and kind as core's StatusText; the tooltip
    gives the state, with *name* before it when the state does not say it."""

    def __init__(self, name: str, drawing: Drawing, good: str, bad: str, parent: QWidget | None = None):
        super().__init__("", drawing, parent)
        self.name, self.good, self.bad = name, good, bad
        self.setCursor(Qt.CursorShape.ArrowCursor)       # it shows, a click does nothing
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.kind, self.state = "", ""
        self.set_status("Unknown", "neutral")

    def set_status(self, text: str, kind: str, tooltip: str = "") -> None:
        self.kind, self.state = kind, text
        first = text if self.name.lower() in text.lower() else f"{self.name}: {text}"
        self.setToolTip("\n".join(t for t in (first, tooltip) if t))
        self.update()

    def text(self) -> str:  # noqa: D102 (StatusText's)
        return self.state

    def colour(self) -> str:
        return self.good if self.kind == "ok" else self.bad


class InfoSymbol(InfoButton):
    """Core's InfoButton with its text framed in the outline's silver, as PS5 CU Unlock's."""

    def border(self) -> str:
        return outline()
