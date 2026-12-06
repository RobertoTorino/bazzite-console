# SPDX-License-Identifier: GPL-3.0-or-later
"""A text names a color as the design draws it (owner, 06-12-2026: the Portal Tour said "a red dot" after core's RED
became our orange). The colors are read from core's theme.py. A color word whose constant has another hue now is
stale: it may not stand in the tours' scripts, the portal's code and tiles, the website's copy, the wiki's pages for
the people using the suite, or the texts the apps and core show (owner, 06-12-2026: Board Test and the GPU Manager
said red too). A red that is a fact stays, and so does core's ALARM_RED: FACTS names the files that have one. The
wiki's Development chapter is left out, since Nexus's development apps keep their own red."""

from __future__ import annotations

import ast
import colorsys
import re
from pathlib import Path

SUITE = Path(__file__).resolve().parents[2]
THEME = SUITE / "core" / "bazzite_console_core" / "theme.py"
WORDS = {"red": "RED", "orange": "ORANGE", "yellow": "YELLOW", "green": "GREEN", "blue": "BLUE", "purple": "PURPLE"}
HUES = (("red", 15), ("orange", 45), ("yellow", 70), ("green", 170), ("blue", 260), ("purple", 345), ("red", 360))
# Read whole, comments and all
TEXTS = ("tools/portal_tour.py", "tools/app_tour.py", "tools/tour_frames.py", "portal/bazzite_console_portal/**/*.py",
         "portal/apps.toml", "dev/website/nexus_website/copy.md", "docs/*.md", "docs/apps/*.md")
# Only the texts in the code are read: what a window shows. Comments and docstrings are not.
SHOWN = ("apps/*/*/**/*.py", "core/bazzite_console_core/**/*.py")
NOT_SHOWN = {"tests", "development"}
FACTS = {                                           # a file with a red that is a fact, and what is red
    "apps/cec/cec_manager/cec.py": "the remote's red key",
    "apps/cec/cec_manager/keys.py": "the remote's red key",
    "apps/remoteplay/remoteplay/controller_test.py": "the light bar's red",
    "apps/controller/controller/main_window.py": "the light bar's red",
    "docs/apps/controller.md": "the light bar's red, and the battery's ALARM_RED at 10 % or less",
    "docs/apps/overlay.md": "a temperature's ALARM_RED from 90 °C",
    "docs/apps/turing.md": "the screen's own red, RED in apps/turing/turing_screen/render.py",
    "docs/SECURITY.md": "Nexus Dependencies' red, RED in core's nexus.py",
}


def colors(source: str) -> dict[str, str]:
    """The color constants of a module: NAME = "#rrggbb", NAME = OTHER, and several on one line."""
    found: dict[str, str] = {}
    for node in ast.parse(source).body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target, value = node.targets[0], node.value
        pairs = (zip(target.elts, value.elts) if isinstance(target, ast.Tuple) and isinstance(value, ast.Tuple)
                 else [(target, value)])
        for name, color in pairs:
            if not isinstance(name, ast.Name):
                continue
            if isinstance(color, ast.Constant) and isinstance(color.value, str) and re.fullmatch("#[0-9a-fA-F]{6}",
                                                                                                 color.value):
                found[name.id] = color.value
            elif isinstance(color, ast.Name) and color.id in found:
                found[name.id] = found[color.id]
    return found


def hue(color: str) -> str:
    """The name of *color*'s hue."""
    red, green, blue = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    degrees = colorsys.rgb_to_hsv(red, green, blue)[0] * 360
    return next(name for name, below in HUES if degrees < below)


def stale(found: dict[str, str]) -> dict[str, str]:
    """The color words the design no longer draws, each with the word for what it draws in their place."""
    return {word: hue(found[name]) for word, name in WORDS.items() if name in found and hue(found[name]) != word}


def named(word: str, text: str) -> list[int]:
    """The lines of *text* that name the color *word*. A name in code (RED, text.red()) is no color word."""
    pattern = re.compile(rf"(?<![\w.])[{word[0].upper()}{word[0]}]{word[1:]}(?![\w(])")
    return [number for number, line in enumerate(text.splitlines(), 1) if pattern.search(line)]


def shown(source: str) -> str:
    """The texts in a module's code, each on the line it starts at; a docstring is no text a window shows."""
    tree = ast.parse(source)
    docstrings = {id(node.body[0].value) for node in ast.walk(tree)
                  if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body
                  and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant)}
    lines = [""] * (len(source.splitlines()) + 1)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
            lines[node.lineno - 1] += " " + node.value.replace("\n", " ")
    return "\n".join(lines)


def test_a_word_is_stale_when_its_color_has_another_hue():
    assert stale(colors('GREEN, ORANGE = "#2e7d32", "#ef6c00"\nRED = ORANGE\n')) == {"red": "orange"}
    assert stale(colors('GREEN, ORANGE = "#2e7d32", "#ef6c00"\nRED = "#c62828"\nYELLOW = "#fdd835"\n')) == {}
    assert stale(colors('BLUE = "#6a1b9a"\nPURPLE = "#6a1b9a"\n')) == {"blue": "purple"}


def test_a_color_word_is_found_but_a_name_in_code_is_not():
    text = 'A red dot.\ncolor = RED\npixel.red() > 60\nRed, green and blue\nLED_RED\ncolored, reduced\n"in red."'
    assert named("red", text) == [1, 4, 7]


def test_only_the_texts_in_the_code_are_shown():
    source = '"""A red docstring."""\nRED = "#ef6c00"    # no red\n\ndef tip():\n    """Red."""\n' \
             '    return ("The box turns "\n            f"red below {LIMIT}.")\n'
    assert named("red", shown(source)) == [6] and named("red", source) == [1, 2, 5, 7]


def test_a_file_with_a_red_that_is_a_fact_is_there():
    assert [path for path in FACTS if not (SUITE / path).is_file()] == []


def test_the_theme_has_the_colors_the_words_stand_for():
    assert set(WORDS.values()) <= set(colors(THEME.read_text(encoding="utf-8")))


def test_no_text_names_a_color_the_design_no_longer_draws():
    words = stale(colors(THEME.read_text(encoding="utf-8")))
    whole = {path for pattern in TEXTS for path in SUITE.glob(pattern)}
    code = {path for pattern in SHOWN for path in SUITE.glob(pattern)
            if not NOT_SHOWN & set(path.relative_to(SUITE).parts)} - whole
    assert whole and code
    wrong = []
    for path in sorted(whole | code):
        name = path.relative_to(SUITE).as_posix()
        if name in FACTS:
            continue
        text = path.read_text(encoding="utf-8")
        text = shown(text) if path in code else text
        wrong += [f"{name}:{line}: says {word}, the design draws {now}"
                  for word, now in words.items() for line in named(word, text)]
    assert not wrong, "\n".join(wrong) + "\nA red that is a fact goes into FACTS, in tools/tests/test_color_words.py."
