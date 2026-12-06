# SPDX-License-Identifier: GPL-3.0-or-later
"""The suite's look: the theme, state colors, the bundled Inter font and shared style sheets.

These values were hard-coded in every app; they live here now and nowhere else.

The theme is one choice for every app of the suite (gunmetal, silver or warm; gunmetal when none is chosen), kept
in ~/.config/bazzite-console/theme and read once when this module is imported, so ACCENT and the rest are the
chosen theme's from the start. A change shows the next time an app starts. apply_theme() puts the theme's palette
and style sheet on the application; create_app() does that for every app on core.

Self-contained (PyQt6 and the standard library). Every app takes it from core; tools/tests/test_no_core_copies.py
fails on a copy."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

from PyQt6.QtGui import QColor, QFontDatabase, QPalette
from PyQt6.QtWidgets import QApplication

FONT_DIR = Path(__file__).resolve().parent / "fonts"


@dataclass(frozen=True)
class PortalColors:
    """The portal's own colors, the same in each of its themes (owner, 05-12-2026: every color of the portal in
    PORTAL_THEMES). Its sizes and fonts are the portal's design.py."""

    box: str = "white"                      # the box of the "i" and of the installed count beside the title
    box_text: str = "#1b1b1b"               # the letter and the figure in such a box
    line: str = "white"                     # the line between the row of symbols and the category strip
    on_orange: str = "white"                # text on the suite's orange: the stage, the banners, the intro's banner
    tab_text: str = "white"                 # the open category's name
    tab_frame: str = "white"                # the open category's frame
    tab_hover: str = "rgba(128,128,128,40)"     # a category's name under the mouse
    tab_hover_frame: str = "#a0a0a0"        # the open category's frame and name under the mouse
    mark_edge: str = "#1b1b1b"              # the outline of the dot and the circle on a tile, and of a symbol's badge
    mark_text: str = "white"                # the sign in a tile's circle and the figure on a symbol's badge
    bolt_edge: str = "black"                # the outline of a charging battery's bolt
    intro_backdrop: str = "#04060c"         # behind the intro
    intro_text: str = "#ffffff"             # the suite's name on the intro, and the light of its glow
    tour_backdrop: str = "black"            # around the Portal Tour's video and under its keys' line
    tour_text: str = "#c0c0c0"              # the Portal Tour's keys' line


@dataclass(frozen=True)
class Theme:
    label: str
    dark: bool
    window: str         # window and dialog background
    base: str           # text fields, lists, tables
    alt: str            # every other row
    text: str
    button: str         # button face, the top of its sheen
    button_low: str     # the bottom of the sheen
    edge: str           # borders
    accent: str         # selection, the page's main action
    accent_text: str    # text on the accent
    outline: str = ""   # the border on hover, focus and selection (owner, 05-11-2026: silver); "" takes the accent
    menu: str = ""      # a menu's background, a right-click one too; "" leaves Qt's own
    red: str = ""       # a failure's color; "" is our orange, as in the suite (owner, 05-12-2026: no red)
    round_symbols: bool = True      # the info and refresh symbols in CU Unlock's look; False: filled in the accent
    portal: PortalColors | None = None  # the portal's own colors (PORTAL_THEMES); None in a theme the portal never uses


# The dark themes' window is black, as CU Unlock's (owner, 04-12-2026). The light Silver keeps its own.
SILVER_TEXT = "#c0c0c0"                 # the text of the dark themes, as CU Unlock's (owner, 05-12-2026)
BLACK_SHEEN = ("#1a1a1a", "#0a0a0a")    # a pill's sheen, top and bottom, as CU Unlock's
# The portal's themes: the portal has a design of its own, and the apps' design changes leave it alone (owner,
# 05-12-2026). Its text is silver too. The portal passes them to create_app() and switch_theme(). Every color of the
# portal is here (owner, 05-12-2026): its own ones in PORTAL_COLORS, the same in each theme.
PORTAL_COLORS = PortalColors(tour_text=SILVER_TEXT)
PORTAL_THEMES: dict[str, Theme] = {
    "gunmetal": Theme("Gunmetal", True, "#000000", "#22262a", "#292d32", SILVER_TEXT, "#4a5058", "#3b4048",
                      "#14171a", "#7e97ad", "#ffffff", "#c0c4c9", portal=PORTAL_COLORS),
    "silver": Theme("Silver", False, "#d5d8dc", "#eceef0", "#e2e5e8", "#1e2226", "#eef0f2", "#c4c8cd",
                    "#8d9298", "#5f7f9c", "#ffffff", "#7d8389",      # a darker silver: light silver vanishes here
                    portal=PORTAL_COLORS),
    "warm": Theme("Warm", True, "#000000", "#292826", "#302e2b", SILVER_TEXT, "#57534d", "#45423d",
                  "#181716", "#b59a6e", "#1b1a18", "#c0c4c9", portal=PORTAL_COLORS),
}
# The apps' themes: the portal's, with CU Unlock's pills' sheen and a black menu in the dark ones (owner,
# 05-12-2026). Silver is the portal's.
THEMES: dict[str, Theme] = {
    name: replace(t, button=BLACK_SHEEN[0], button_low=BLACK_SHEEN[1], menu=t.window) if t.dark
    else t
    for name, t in PORTAL_THEMES.items()
}
DEFAULT_THEME = "gunmetal"
# The dark themes' gray window before 04-12-2026, for the apps that keep it (PlayStation Quiz).
GRAY_WINDOW = {"gunmetal": "#2b2f34", "warm": "#35332f"}


def theme_file() -> Path:
    """Where the chosen theme is kept, for every app of the suite."""
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "bazzite-console" / "theme"


def theme_name(path: Path | None = None) -> str:
    """The chosen theme's name; the default when none is chosen or the file names no theme."""
    try:
        name = (path or theme_file()).read_text(encoding="utf-8").strip().lower()
    except OSError:
        return DEFAULT_THEME
    return name if name in THEMES else DEFAULT_THEME


def save_theme_name(name: str, path: Path | None = None) -> None:
    """Choose the theme for every app; each one takes it the next time it starts."""
    if name not in THEMES:
        raise ValueError(f"no theme {name!r}: {', '.join(THEMES)}")
    path = path or theme_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(name + "\n", encoding="utf-8")


THEME = THEMES[theme_name()]

# Result colors and the logo's purple. A state shows as a colored edge or dot on the theme's surfaces.
GREEN, ORANGE, BLUE, GREY = "#2e7d32", "#ef6c00", "#1565c0", "#3a3f4b"
RED = ORANGE                    # no red: our orange takes its place, in the apps and the portal (owner, 05-12-2026)
LED_RED = "#c62828"             # a red that is a fact, not a state: the color of a real LED
# The exception to "no red" (owner, 06-12-2026): the second step of a state that has two, past the orange one, so the
# steps differ. A temperature from 90 °C in System Overlay, a battery at 10 % or less in the Controller Manager.
ALARM_RED = "#c62828"
PURPLE = "#6a1b9a"
ACCENT = THEME.accent


RING = "#333333"                        # CU Unlock's line: the round symbols' ring and the menus' edge


def ring(theme: Theme = THEME) -> str:
    """The thin line of a round symbol and a menu in *theme*. A dark theme's own edge is as dark as its black
    window, so it takes CU Unlock's line there. A light theme keeps its edge."""
    return RING if theme.dark else theme.edge


def outline(theme: Theme = THEME) -> str:
    """The border a control shows under the mouse, with the focus or chosen: silver in the suite's themes (owner,
    05-11-2026), the accent in a theme without its own."""
    return theme.outline or theme.accent


OUTLINE = outline()
YELLOW = "#fdd835"                      # "running": never confused with a failed (orange) state
ACTIVE_RED, ACTIVE_RED_HOVER = ORANGE, "#f57c00"      # a switch that is on: orange, lighter under the mouse
STATE_COLORS = {"ok": GREEN, "warn": ORANGE, "bad": RED, "info": BLUE, "neutral": GREY}

# The outline on hover for every input control (the bisect and unlock GUIs apply it app-wide).
HOVER_STYLESHEET = (
    "QPushButton:hover, QCheckBox:hover, QComboBox:hover, QSpinBox:hover, QLineEdit:hover {"
    f"  border: 1px solid {OUTLINE};"
    "   border-radius: 6px;"
    "}"
)


SURFACE_BORDER = (4, 1, 1, 1)           # left, top, right, bottom, in px


def _sheen(theme: Theme, reverse: bool = False) -> str:
    top, bottom = (theme.button_low, theme.button) if reverse else (theme.button, theme.button_low)
    return f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {top}, stop:1 {bottom})"


def surface_style(colour: str | None = None, selector: str = "QFrame", radius: int = 8,
                  theme: Theme = THEME) -> str:
    """A status tile or pill on the theme: its surface and edge, and *color* (a state, a category) as a thick
    left edge, in the edge's color for a neutral one. The text keeps the theme's color. The border takes
    SURFACE_BORDER of the room inside: a tile or pill gives that back from its margins or padding."""
    return (f"{selector} {{ background:{_sheen(theme)}; border:1px solid {theme.edge}; "
            f"border-left:4px solid {colour or theme.edge}; border-radius:{radius}px; color:{theme.text}; }}")


def muted(theme: Theme = THEME) -> str:
    """Secondary text (a version, a hint): the text color toned down towards the window."""
    text, window = QColor(theme.text), QColor(theme.window)
    return QColor.fromRgbF(*((a + b) / 2 for a, b in zip(text.getRgbF()[:3], window.getRgbF()[:3]))).name()


def palette(theme: Theme = THEME) -> QPalette:
    p = QPalette()
    role = QPalette.ColorRole
    for r, colour in (
        (role.Window, theme.window), (role.WindowText, theme.text), (role.Base, theme.base),
        (role.AlternateBase, theme.alt), (role.Text, theme.text), (role.Button, theme.button_low),
        (role.ButtonText, theme.text), (role.ToolTipBase, theme.base), (role.ToolTipText, theme.text),
        (role.Highlight, theme.accent), (role.HighlightedText, theme.accent_text), (role.Link, theme.accent),
        (role.BrightText, "#ffffff"), (role.Light, QColor(theme.button).lighter(130).name()),
        (role.Midlight, theme.button), (role.Mid, muted(theme)), (role.Dark, theme.edge),
        (role.Shadow, theme.edge),
        (role.PlaceholderText, muted(theme)),
    ):
        p.setColor(r, QColor(colour))
    disabled = QColor(theme.text)
    disabled.setAlpha(110)
    for r in (role.Text, role.WindowText, role.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, r, disabled)
    return p


def stylesheet(theme: Theme = THEME) -> str:
    """The theme's controls: buttons and tabs with a sheen, thin borders, the outline on hover, focus and the chosen
    tab, the accent on selection, and a menu in the theme's menu color (the apps' dark themes: black)."""
    return f"""
QPushButton, QToolButton {{
    background:{_sheen(theme)}; border:1px solid {theme.edge}; border-radius:5px; padding:4px 14px;
    color:{theme.text};
}}
QPushButton:hover, QToolButton:hover {{ border-color:{outline(theme)}; }}
QPushButton:pressed, QToolButton:pressed, QToolButton:checked {{ background:{_sheen(theme, reverse=True)}; }}
QPushButton:disabled, QToolButton:disabled {{ color:{muted(theme)}; }}
QLineEdit, QPlainTextEdit, QTextEdit, QTextBrowser, QSpinBox, QDoubleSpinBox, QComboBox, QListView, QTreeView,
QTableView {{ border:1px solid {theme.edge}; border-radius:4px; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border-color:{outline(theme)};
}}
QTabWidget::pane {{ border:1px solid {theme.edge}; border-radius:4px; top:-1px; }}
QTabBar::tab {{
    background:{_sheen(theme)}; border:1px solid {theme.edge}; border-bottom:none; padding:6px 16px;
    border-top-left-radius:5px; border-top-right-radius:5px; margin-right:2px; color:{theme.text};
}}
QTabBar::tab:selected {{ background:{theme.window}; border-top:2px solid {outline(theme)}; }}
QHeaderView::section {{
    background:{_sheen(theme)}; border:none; border-right:1px solid {theme.edge}; padding:4px 8px;
    color:{theme.text};
}}
QProgressBar {{ border:1px solid {theme.edge}; border-radius:4px; background:{theme.base}; text-align:center; }}
QProgressBar::chunk {{ background:{theme.accent}; border-radius:3px; }}
QScrollBar:vertical {{ background:{theme.base}; width:12px; }}
QScrollBar::handle:vertical {{
    background:{theme.button}; border:1px solid {theme.edge}; border-radius:5px; min-height:24px;
}}
QScrollBar:horizontal {{ background:{theme.base}; height:12px; }}
QScrollBar::handle:horizontal {{
    background:{theme.button}; border:1px solid {theme.edge}; border-radius:5px; min-width:24px;
}}
QScrollBar::add-line, QScrollBar::sub-line {{ width:0; height:0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background:none; }}
""" + _menu(theme)


def _menu(theme: Theme) -> str:
    """A menu in the theme's menu color, with a thin ring as its edge; nothing in a theme without one."""
    if not theme.menu:
        return ""
    return f"""QMenu {{ background:{theme.menu}; color:{theme.text}; border:1px solid {ring(theme)}; padding:4px; }}
QMenu::item {{ padding:5px 18px; border-radius:4px; background:transparent; }}
QMenu::item:selected {{ background:{theme.accent}; color:{theme.accent_text}; }}
QMenu::item:disabled {{ color:{muted(theme)}; }}
QMenu::separator {{ height:1px; background:{ring(theme)}; margin:4px 8px; }}
"""


def apply_theme(app: QApplication, extra: str = "", theme: Theme = THEME) -> None:
    """The theme's palette and style sheet on *app*, with *extra* (the app's own app-wide sheet) after it."""
    app.setPalette(palette(theme))
    app.setStyleSheet(stylesheet(theme) + extra)


def load_fonts(font_dir: Path = FONT_DIR) -> set[str]:
    """Register the bundled Inter TTFs with Qt; returns the font families that were added."""
    families: set[str] = set()
    for ttf in sorted(font_dir.glob("Inter-*.ttf")):
        font_id = QFontDatabase.addApplicationFont(str(ttf))
        if font_id >= 0:
            families.update(QFontDatabase.applicationFontFamilies(font_id))
    return families


@lru_cache(maxsize=1)
def header_font() -> str:
    """CSS font-family for titles and metric boxes. macOS uses SF Pro, which has a real heavy weight;
    elsewhere the bundled Inter (SIL OFL) gives the same look instead of a thinner fallback."""
    if sys.platform == "darwin":
        return ""
    return "font-family:'Inter';" if "Inter" in load_fonts() else ""
