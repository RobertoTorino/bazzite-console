# SPDX-License-Identifier: GPL-3.0-or-later
"""The round symbols (symbols.py) and the emulator managers' black design (gaming.py): CU Unlock's look, a state
symbol's two colors, the info symbol's text and frame, and each drawing inside its ring."""

from __future__ import annotations

import pytest
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QLabel

from bazzite_console_core import gaming, symbols, theme, widgets


@pytest.fixture
def gaming_theme(qapp):
    """The widgets in the managers' theme, as create_app(theme=gaming.THEME) sets it; the suite's again after."""
    before = widgets.current_theme()
    widgets.set_theme(gaming.THEME)
    yield
    widgets.set_theme(before)


def _lit(symbol, colour: str) -> list[tuple[int, int]]:
    """The pixels inside the ring that have about *color*."""
    image = symbol.grab().toImage()
    want, middle = QColor(colour), (symbol.SIZE - 1) / 2
    return [(x, y) for x in range(symbol.SIZE) for y in range(symbol.SIZE)
            if (x - middle) ** 2 + (y - middle) ** 2 < (middle - 3) ** 2
            and all(abs(a - b) < 40 for a, b in zip(image.pixelColor(x, y).getRgb()[:3], want.getRgb()[:3]))]


def test_the_black_design():
    """CU Unlock's colors (owner, 04-12-2026): black, silver text, #333333 lines; the blue the accent, orange for red."""
    design = gaming.THEME
    assert (design.window, design.text, design.edge, design.outline) == ("#000000", "#c0c0c0", "#333333", "#c0c0c0")
    assert design.accent == gaming.BLUE and gaming.BAD == theme.ORANGE and gaming.OUTLINE == gaming.SILVER
    assert "white" not in gaming.STYLESHEET and f"color:{gaming.SILVER}" in gaming.STYLESHEET
    assert f"border:1px solid {gaming.LINE}" in gaming.surface_style()


def test_a_state_symbol_is_blue_when_well_and_orange_otherwise(gaming_theme):
    symbol = gaming.state_symbol("Steam", symbols.steam)
    assert symbol.width() == symbol.height() == 28
    symbol.set_status("Steam signed in", "ok", "Games in Steam can start.")
    assert symbol.colour() == gaming.BLUE and symbol.kind == "ok" and symbol.text() == "Steam signed in"
    assert symbol.toolTip() == "Steam signed in\nGames in Steam can start."       # the state names it already
    assert _lit(symbol, gaming.BLUE)
    for kind in ("bad", "warn", "neutral"):
        symbol.set_status("Steam not signed in", kind)
        assert symbol.colour() == gaming.BAD
    assert _lit(symbol, gaming.BAD) and not _lit(symbol, gaming.BLUE)


def test_a_state_symbol_names_what_the_state_leaves_out(gaming_theme):
    symbol = gaming.state_symbol("shadPS4", symbols.install)
    symbol.set_status("Not installed", "warn", "Install shadPS4 first.")
    assert symbol.toolTip() == "shadPS4: Not installed\nInstall shadPS4 first."


@pytest.mark.parametrize("drawing", [symbols.install, symbols.gamepad, symbols.globe, symbols.steam])
def test_each_drawing_lies_inside_the_ring(gaming_theme, drawing):
    """The sign is in the middle square, half the symbol, and the circle around it stays black."""
    symbol = gaming.state_symbol("X", drawing)
    symbol.set_status("X", "ok")
    lit = _lit(symbol, gaming.BLUE)
    xs, ys = [x for x, _ in lit], [y for _, y in lit]
    assert lit and min(xs) >= 6 and max(xs) <= 21 and min(ys) >= 6 and max(ys) <= 21
    image = symbol.grab().toImage()
    assert image.pixelColor(4, 14).name() == "#000000"      # inside the ring, beside the sign


def test_the_info_symbol_is_cu_unlocks(gaming_theme):
    """An italic i in silver in the ring, 28 px, its text in a silver frame, no style sheet of its own."""
    symbol = gaming.about_symbol("PS5 X Manager", "1.2.3", gaming.popup_link("https://example.org", "Wiki"))
    assert isinstance(symbol, widgets.InfoButton) and symbol.width() == 28 and symbol.styleSheet() == ""
    assert symbol.text_ == ("<b>PS5 X Manager</b><br>Version 1.2.3<br>"
                            f"<a href='https://example.org' style='color:{gaming.SILVER};'>Wiki</a>")
    assert symbol.border() == gaming.SILVER and symbol.colour() == gaming.SILVER
    assert _lit(symbol, gaming.SILVER)
    symbol.show_text()
    assert gaming.SILVER in symbol.popup.findChild(QLabel).styleSheet()
    symbol.popup.close()


def test_cores_symbols_are_cu_unlocks(qapp):
    """Every app's symbols take CU Unlock's look (owner, 05-12-2026): core's info, refresh and share symbols are
    round symbols of 28 px, drawn without a style sheet. The info text keeps its frame in the accent."""
    for symbol in (widgets.InfoButton("text"), widgets.RefreshButton(), widgets.ShareButton()):
        assert isinstance(symbol, widgets.RoundSymbol)
        assert symbol.width() == symbol.height() == 28 and symbol.styleSheet() == ""
    assert widgets.InfoButton("text").border() == widgets.accent()
    assert symbols.InfoSymbol("text").border() == widgets.outline()


@pytest.mark.parametrize("cls", ["InfoButton", "RefreshButton", "ShareButton"])
def test_cores_symbols_draw_a_ring_on_the_window(qapp, cls):
    """The circle is the window's color and its edge the ring, as CU Unlock's."""
    symbol = getattr(widgets, cls)(*(["text"] if cls == "InfoButton" else []))
    design = widgets.current_theme()
    image = symbol.grab().toImage()
    edge, window = QColor(theme.ring(design)), QColor(design.window)
    top = image.pixelColor(symbol.SIZE // 2, 0)                         # on the ring
    assert abs(top.red() - edge.red()) < abs(top.red() - window.red())
    inside = image.pixelColor(3, symbol.SIZE // 2 + 6)                  # inside the ring, beside the sign
    assert inside.name() == window.name()


@pytest.mark.parametrize("name", ["gunmetal", "warm", "silver"])
def test_the_ring_shows_in_every_suite_theme(qapp, name):
    """A dark theme's edge is as dark as its black window: the ring takes #333333 there, so it can be seen."""
    before = widgets.current_theme()
    widgets.set_theme(theme.THEMES[name])
    try:
        design = theme.THEMES[name]
        assert symbols.ring(design) == ("#333333" if design.dark else design.edge)
        symbol = symbols.RoundSymbol("Read again", symbols.install)
        image = symbol.grab().toImage()
        edge, window = QColor(symbols.ring(design)), QColor(design.window)
        top = image.pixelColor(symbol.SIZE // 2, 0)                    # on the ring
        assert abs(top.red() - edge.red()) < abs(top.red() - window.red())
    finally:
        widgets.set_theme(before)
