# SPDX-License-Identifier: GPL-3.0-or-later
"""The gaming apps' look: one blue, #0A55B0 (owner, 17-10-2026), on core's widgets. The emulator and console managers
take it from here: KytyPS5, PCSX2, PPSSPP, RPCS3, shadPS4, Vita3K and Xenia. It was a copy in each until 04-12-2026,
the same code in every one (owner, 04-12-2026: one template for every app). The style sheet goes on the main window,
so everything in it takes the blue and the rest of the suite keeps core's purple. The tabs are pills as the ones
above them (owner, 18-11-2026), the chosen one filled blue, and the choice boxes (the Remove folder question) are
flat, outlined like the buttons, on no background of their own (owner, 24-10-2026, for PS5 PCSX2 Manager, the
pattern for every manager).

The managers draw in a black design of their own, as PS5 CU Unlock (owner, 04-12-2026): a black window, silver
text, #333333 lines, whatever theme the suite has. Five colors at most: black, the blue, green, orange and silver.
Orange (BAD) takes the place of red. Their states are round symbols in the title row (core's symbols.py), blue while
all is well and orange otherwise, and an info symbol gives the app's version and its links."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QLabel, QPushButton, QWidget

from . import symbols
from .symbols import InfoSymbol, StateSymbol
from .theme import GREEN, ORANGE, Theme, header_font
from .theme import surface_style as _surface_style
from .widgets import Pill

__all__ = ["ARROW", "BAD", "BLUE", "BLUE_CHOSEN", "BLUE_HOVER", "BLUE_LINE", "BLUE_PRESSED", "BLUE_TINT", "CAPTION",
           "DISABLED", "GREEN", "HOVER_SHEEN", "InfoButton", "LINE", "LINK_ON_DARK", "ORANGE", "OUTLINE", "SHEEN",
           "SILVER", "STYLESHEET", "THEME", "about_symbol", "action_pill", "apply", "caption_link", "link",
           "popup_link", "primary_button", "state_symbol", "surface_style", "tinted"]

SILVER = "#c0c0c0"                      # every text (owner, 04-12-2026), as PS5 CU Unlock's
LINE = "#333333"                        # the lines and the symbols' ring, as CU Unlock's
BAD = ORANGE                            # what is not well: orange, in place of red (owner, 04-12-2026)
BLUE = "#0A55B0"
ARROW = (Path(__file__).resolve().parent / "arrow-down.svg").as_posix()     # a choice box's arrow, a thin chevron
BLUE_HOVER = "#2A6CC4"
BLUE_PRESSED = "#08448D"
BLUE_TINT = "#1A0A55B0"                 # #AARRGGBB: 10 % blue, for hover and every other table row
BLUE_LINE = "#590A55B0"                 # 35 % blue, for outlines
BLUE_CHOSEN = "#4D0A55B0"               # 30 % blue: a table's chosen row, told from the blue header above the
                                        # first row (owner, 20-11-2026); the text keeps the theme's color
LINK_ON_DARK = "#5B93DA"                # #0A55B0 is too dark to read as a link on a dark window
DISABLED = "#80808080"                  # 50 % gray: a disabled button, readable as such on light and dark
# The managers' theme, CU Unlock's black design with the blue as its accent; create_app() takes it.
THEME = Theme("Gaming", True, window="#000000", base="#050505", alt="#0c0c0c", text=SILVER, button="#1a1a1a",
              button_low="#0a0a0a", edge=LINE, accent=BLUE, accent_text=SILVER, outline=SILVER, menu="#000000")
OUTLINE = SILVER

def tinted(colour: str, amount: float = 0.1) -> str:
    """*color* with *amount* of the blue mixed in, opaque: a tint that keeps the surface it is on."""
    base, blue = QColor(colour), QColor(BLUE)
    mixed = QColor.fromRgbF(*(b * (1 - amount) + a * amount for a, b in zip(blue.getRgbF()[:3], base.getRgbF()[:3])))
    return mixed.name()


# A pill's surface, as core draws it (theme's sheen), for the tabs, which are pills too (owner, 18-11-2026)
SHEEN = (f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {THEME.button}, "
         f"stop:1 {THEME.button_low})")
# The pill's surface under the mouse: the theme's sheen with the blue tint mixed into both of its stops, so it
# stays a sheen (a translucent tint over the pill showed the window behind it instead; owner, 24-10-2026).
HOVER_SHEEN = (f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {tinted(THEME.button)}, "
               f"stop:1 {tinted(THEME.button_low)})")


STYLESHEET = f"""
QPushButton {{ border:1px solid {BLUE_LINE}; border-radius:6px; padding:5px 14px; background:palette(button); }}
QPushButton:hover {{ border-color:{OUTLINE}; background:{BLUE_TINT}; }}
QPushButton:pressed {{ background:{BLUE_LINE}; }}
QPushButton:disabled {{ color:{DISABLED}; border-color:{DISABLED}; background:palette(window); }}
QPushButton[primary="true"] {{ background:{BLUE}; border-color:{BLUE}; color:{SILVER}; font-weight:700;
                               padding:5px 18px; }}
QPushButton[primary="true"]:hover {{ background:{BLUE_HOVER}; border-color:{OUTLINE}; }}
QPushButton[primary="true"]:pressed {{ background:{BLUE_PRESSED}; border-color:{BLUE_PRESSED}; }}
QPushButton[primary="true"]:disabled {{ background:palette(window); border-color:{DISABLED};
                                        color:{DISABLED}; }}
QTableWidget {{ border:1px solid {BLUE_LINE}; border-radius:6px; gridline-color:{BLUE_TINT};
                alternate-background-color:{BLUE_TINT}; selection-background-color:{BLUE_CHOSEN};
                selection-color:{THEME.text}; }}
QHeaderView::section {{ background:{BLUE}; color:{SILVER}; font-weight:700; border:none;
                        border-right:1px solid {BLUE_HOVER}; padding:5px 8px; }}
QPlainTextEdit {{ border:1px solid {BLUE_LINE}; border-radius:6px; }}
QComboBox {{ border:1px solid {BLUE_LINE}; border-radius:6px; padding:3px 8px; background:transparent; }}
QComboBox:hover {{ border-color:{OUTLINE}; background:{BLUE_TINT}; }}
QComboBox:disabled {{ color:{DISABLED}; border-color:{DISABLED}; background:palette(window); }}
QComboBox::drop-down {{ border:none; width:24px; subcontrol-origin:padding; subcontrol-position:center right; }}
QComboBox::down-arrow {{ image:url({ARROW}); width:10px; height:10px; }}
QComboBox QAbstractItemView {{ border:1px solid {BLUE_LINE}; selection-background-color:{BLUE};
                               selection-color:{SILVER}; }}
QTabWidget::pane {{ border:none; }}
QTabBar::tab {{ padding:17px 6px; min-width:80px; min-height:24px; font-size:17px; font-weight:800; margin-right:8px;
                background:{SHEEN}; color:{THEME.text}; border:1px solid {THEME.edge};
                border-left:4px solid {BLUE}; border-radius:8px; }}
QTabBar::tab:last {{ margin-right:0; }}
QTabBar::tab:selected {{ background:{BLUE}; color:{SILVER}; }}
QTabBar::tab:hover:!selected {{ background:{HOVER_SHEEN}; }}
"""


def apply(window: QWidget) -> None:
    """The style sheet, and the blue as the window's selection color."""
    # The tabs in the pills' own type (core's header font, known once the application runs)
    window.setStyleSheet(STYLESHEET + f"QTabBar::tab {{ {header_font()} }}")
    palette = window.palette()
    palette.setColor(QPalette.ColorRole.Highlight, QColor(BLUE))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(SILVER))
    window.setPalette(palette)


def link(widget: QWidget, url: str, text: str) -> str:
    """A link in rich text, in the blue (lighter on a dark window). Colored in the HTML: a QLabel under a style
    sheet draws links in the default blue, whatever its palette says."""
    dark = widget.palette().color(QPalette.ColorRole.Window).lightness() < 128
    return f"<a href='{url}' style='color:{LINK_ON_DARK if dark else BLUE};'>{text}</a>"


CAPTION = "font-size:12px; font-weight:600;"        # a pill's caption (core's MetricBox): Click to refresh


def caption_link(widget: QWidget, url: str, text: str) -> str:
    """A link that reads as a pill's caption (owner, 18-11-2026: the release notes and the wiki as Click to
    refresh): the window's own text color and no underline; a click still opens it. For a label styled CAPTION."""
    colour = widget.palette().color(QPalette.ColorRole.WindowText).name()
    return f"<a href='{url}' style='color:{colour}; text-decoration:none;'>{text}</a>"


def primary_button(text: str, tooltip: str = "") -> QPushButton:
    """A main action, filled blue (in place of core's accent_button, outlined in the suite's purple)."""
    button = QPushButton(text)
    button.setToolTip(tooltip)
    button.setProperty("primary", True)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def action_pill(value: str, caption: str, tooltip: str) -> Pill:
    """A pill that does something (Refresh, Install RPCS3…), as the boxes beside it: the blue left edge only,
    also under the mouse and the keyboard focus (owner, 24-10-2026: no border all round); the blue tint under the
    mouse says it can be clicked, as a button's hover does. The keyboard focus alone changes nothing: the first
    pill has it when the window opens, and showed another background than the boxes beside it (owner,
    24-10-2026)."""
    pill = Pill(value, caption, tooltip, BLUE)
    pill.setStyleSheet(pill.styleSheet()
                       + f"#pill:focus {{ border-color:{THEME.edge}; border-left-color:{BLUE}; }}"
                       f"#pill:hover {{ border-color:{THEME.edge}; border-left-color:{BLUE}; "
                       f"background:{HOVER_SHEEN}; }}")
    return pill


def surface_style(colour: str | None = None, selector: str = "QFrame", radius: int = 8) -> str:
    """Core's surface_style in the managers' theme."""
    return _surface_style(colour, selector, radius, THEME)


InfoButton = InfoSymbol                 # the managers' info symbols, as CU Unlock's (owner, 04-12-2026)


def state_symbol(name: str, drawing: symbols.Drawing) -> StateSymbol:
    """A state of the title row as a symbol: blue while all is well, orange otherwise (owner, 04-12-2026: the two
    colors of the symbols, in place of green and red). *name* goes before the state in the tooltip."""
    return StateSymbol(name, drawing, BLUE, BAD)


def popup_link(url: str, text: str) -> str:
    """A link in an info symbol's text: silver and underlined, as all its text is silver."""
    return f"<a href='{url}' style='color:{SILVER};'>{text}</a>"


def about_symbol(name: str, version: str, links: str) -> InfoSymbol:
    """The info symbol at the right end of the title row: the app's name and version, then *links* (the release
    notes and the wiki). The version left the title for it (owner, 04-12-2026)."""
    symbol = InfoSymbol(f"<b>{name}</b><br>Version {version}<br>{links}", "The version, the release notes and the wiki")
    symbol.setFocusPolicy(Qt.FocusPolicy.ClickFocus)    # the first pill keeps the focus when the window opens
    return symbol
