# SPDX-License-Identifier: GPL-3.0-or-later
"""The portal's default design (design.py): its sizes and fonts in one place, read by the view."""

import ast
import io
import re
import tokenize
from pathlib import Path

from bazzite_console_portal import bigpicture, design
from bazzite_console_portal.design import Size

PACKAGE = Path(design.__file__).parent


def test_a_size_scales_and_keeps_its_least():
    assert Size(44).at(1.0) == 44 and Size(44).at(0.68) == 30
    assert Size(24, 16).at(0.5) == 16                 # never below its least
    assert Size(2, 1).at(0.2) == 1


def test_the_view_takes_its_sizes_from_the_design():
    """The view's names are the design's, not copies: a change in design.py changes the view."""
    for name in ("TILE_W", "TILE_H", "ICON_PX", "SYMBOL_PX", "GLYPH_PX", "PILL_W", "SETTING_H", "FULL_HEIGHT",
                 "SMALLEST", "PLACE_W", "LOGO_SHARE"):
        assert getattr(bigpicture, name) is getattr(design, name), name


def test_no_font_size_is_written_into_the_view():
    """Every font size of the view is a name of the design (owner, 05-12-2026): none is a number in the code."""
    for module in ("bigpicture.py", "main_window.py", "tour.py"):
        text = (PACKAGE / module).read_text(encoding="utf-8")
        assert not re.search(r"font-size:\s*\d", text), module
        assert not re.search(r"setPixelSize\(max\(\d", text), module


def test_no_color_is_written_into_the_view():
    """Every color of the view comes from the theme, its own ones from PORTAL_THEMES (owner, 05-12-2026). Comments and
    docstrings may name a color. A cloud's inside cleared with QColor("black") (glyphs.py) shows no color, and is not
    checked."""
    color = re.compile(r"#[0-9a-fA-F]{6}\b|rgba\(\d|\b(?:white|black)\b")
    for module in ("bigpicture.py", "main_window.py", "tour.py", "looks.py"):
        source = (PACKAGE / module).read_text(encoding="utf-8")
        docstrings = {node.body[0].value.lineno for node in ast.walk(ast.parse(source))
                      if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and node.body
                      and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant)}
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type == tokenize.COMMENT or token.start[0] in docstrings:
                continue
            assert not color.search(token.string), f"{module}:{token.start[0]}: {token.line.strip()}"
