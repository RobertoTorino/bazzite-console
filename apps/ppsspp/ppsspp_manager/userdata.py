# SPDX-License-Identifier: GPL-3.0-or-later
"""What the app writes in PPSSPP's settings: PSP/SYSTEM/ppsspp.ini on PPSSPP's memory stick (~/.config/ppsspp,
games.ppsspp_home). Never while PPSSPP runs: it keeps its settings in memory and writes the whole file back when it
closes.

PPSSPP writes "Key = Value" under [Section], keys matched whatever their case, booleans as True and False, with a
UTF-8 byte order mark first (its IniFile::Save); it reads a missing key as its default. The file is changed line by
line: every other line and its order stay as PPSSPP wrote it, and the mark too (read_lines, write_lines).

What the app owns, set when the window opens, after an install and before PPSSPP opens (prepare; owner, 03-11-2026,
from the earlier implementation's PS5 PPSSPP Manager): PPSSPP's notice of a newer release off ([General]
CheckForNewVersion). A newer PPSSPP comes with a later app version so the manager's release pin stays aligned; the
notice is on PPSSPP's main screen, which Game Mode never shows.

A game's own settings hold its Screen setting (read_screen, write_screen)."""

from __future__ import annotations

import os
from pathlib import Path

# The settings the app owns: section, key, value, and what it did in the app's words.
OWNED = (("General", "CheckForNewVersion", "False", "its notice of a newer release off"),)


def settings_path(memstick: Path) -> Path:
    """ppsspp.ini on PPSSPP's memory stick."""
    return memstick / "PSP" / "SYSTEM" / "ppsspp.ini"


def _key_of(line: str) -> str:
    return line.split("=", 1)[0].strip().lower() if "=" in line and not line.lstrip().startswith("[") else ""


def ini_value(lines: list[str], section: str, key: str) -> str | None:
    """The value of *key* in *section*, as the file has it; None when the file does not name it."""
    inside = False
    for line in lines:
        text = line.strip()
        if text.startswith("[") and text.endswith("]"):
            inside = text[1:-1].strip().lower() == section.lower()
        elif inside and _key_of(line) == key.lower():
            return line.split("=", 1)[1].strip()
    return None


def ini_set(lines: list[str], section: str, key: str, value: str) -> None:
    """Sets *key* in *section* to *value* ("Key = Value", as PPSSPP writes it), in place when the file names it,
    else at the section's end; a section the file lacks is added at the end."""
    inside, last = False, -1
    for n, line in enumerate(lines):
        text = line.strip()
        if text.startswith("[") and text.endswith("]"):
            if inside:
                break
            inside = text[1:-1].strip().lower() == section.lower()
            if inside:
                last = n
        elif inside:
            if _key_of(line) == key.lower():
                lines[n] = f"{key} = {value}"
                return
            if text:
                last = n
    if last < 0:
        if lines and lines[-1].strip():
            lines.append("")
        lines.append(f"[{section}]")
        last = len(lines) - 1
    lines.insert(last + 1, f"{key} = {value}")


BOM = "\ufeff"


def read_lines(path: Path) -> tuple[list[str], bool]:
    """The file's lines without its byte order mark, and whether it had one; ([], False) for no file."""
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    bom = text.startswith(BOM)
    text = text.removeprefix(BOM)
    return (text.rstrip("\n").split("\n") if text.strip() else []), bom


def write_lines(path: Path, lines: list[str], bom: bool = False) -> None:
    """The file written whole, with the byte order mark it had."""
    path.parent.mkdir(parents=True, exist_ok=True)
    work = path.with_name(f".{path.name}.{os.getpid()}")
    work.write_text((BOM if bom else "") + "\n".join(lines) + "\n", encoding="utf-8")
    work.replace(path)


def prepare(memstick: Path) -> list[str]:
    """Brings ppsspp.ini to what the app owns (OWNED); returns what changed, [] when nothing did. OSError is the
    caller's. The caller makes sure PPSSPP does not run."""
    path = settings_path(memstick)
    lines, bom = read_lines(path)
    done = []
    for section, key, value, said in OWNED:
        if (ini_value(lines, section, key) or "").lower() != value.lower():
            ini_set(lines, section, key, value)
            done.append(said)
    if done:
        write_lines(path, lines, bom)
    return done


def play_times(memstick: Path) -> dict[str, tuple[int, int]]:
    """The play time PPSSPP counts per game (its PlayTimeTracker, [PlayTime] in ppsspp.ini): the game's code to
    (seconds played, when it was last played, a Unix time), as PPSSPP writes "ULUS10521 = 5400,1795000000"."""
    lines, _ = read_lines(settings_path(memstick))
    times: dict[str, tuple[int, int]] = {}
    inside = False
    for line in lines:
        text = line.strip()
        if text.startswith("[") and text.endswith("]"):
            inside = text[1:-1].strip().lower() == "playtime"
        elif inside and "=" in text:
            code, value = (part.strip().strip('"') for part in text.split("=", 1))
            seconds, _, last = value.partition(",")
            if code and seconds.strip().isdigit():
                times[code] = (int(seconds), int(last) if last.strip().isdigit() else 0)
    return times


def played(seconds: int) -> str:
    """A play time in words: "3 h 5 min", "12 min", "40 s"."""
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours} h {minutes} min"
    if minutes:
        return f"{minutes} min" + (f" {secs} s" if secs else "")
    return f"{secs} s"


# --- A game's own settings (the Screen setting column) ------------------------------------------------------------
# Owner, 29-11-2026: each manager keeps a Screen setting per game. PPSSPP 1.20.4 reads a game's own settings from
# <ID>_ppsspp.ini beside ppsspp.ini (PathUtil.cpp GetGameConfigFilePath, searchPath PSP/SYSTEM: NativeApp.cpp) when
# the file is there, before the game starts (PSPLoaders.cpp LoadGameConfig, by the DISC_ID of its PARAM.SFO). A key
# the file does not name keeps ppsspp.ini's value (ConfigSettings.cpp ReadFromIniSection, applyDefaultIfMissing
# false). Three sections are not kept that way: the controller mapping goes back to PPSSPP's own without a
# [ControlMapping] (KeyMap.cpp LoadFromIni), and the post-processing shaders are off without [PostShaderList] and
# [PostShaderSetting] (Config.cpp LoadGameConfig). A new file gets them from controls.ini and ppsspp.ini, as
# PPSSPP's own SaveGameConfig writes them.
ORIGINAL, FILL = "original", "fill"
SCREENS = {ORIGINAL: "Original", FILL: "Fill screen"}
LAYOUT, LAYOUT_BEFORE = "DisplayLayout.Landscape", "Graphics"      # PPSSPP reads [Graphics] while there is no layout
STRETCH = "DisplayStretch"
CONTROLS = "controls.ini"
KEPT = ((CONTROLS, "ControlMapping"), ("ppsspp.ini", "PostShaderList"), ("ppsspp.ini", "PostShaderSetting"))


def game_config(memstick: Path, disc_id: str) -> Path:
    """The game's own settings beside ppsspp.ini."""
    return settings_path(memstick).with_name(f"{disc_id}_ppsspp.ini")


def _has_section(lines: list[str], section: str) -> bool:
    return any(line.strip().lower() == f"[{section.lower()}]" for line in lines)


def _section(lines: list[str], section: str) -> list[str]:
    """The section's header and lines, the empty ones at its end left out; [] when the file has none."""
    found, inside = [], False
    for line in lines:
        text = line.strip()
        if text.startswith("[") and text.endswith("]"):
            inside = text[1:-1].strip().lower() == section.lower()
        if inside:
            found.append(line)
    while found and not found[-1].strip():
        found.pop()
    return found


def _stretch(lines: list[str]) -> str | None:
    """DisplayStretch as PPSSPP reads it: from the layout's section, from [Graphics] while there is none."""
    section = LAYOUT if _has_section(lines, LAYOUT) else LAYOUT_BEFORE
    return ini_value(lines, section, STRETCH)


def read_screen(memstick: Path, disc_id: str) -> str:
    """The screen choice the game starts with: its own settings, else ppsspp.ini's; ORIGINAL (PPSSPP's default)
    without either."""
    value = _stretch(read_lines(game_config(memstick, disc_id))[0])
    if value is None:
        value = _stretch(read_lines(settings_path(memstick))[0])
    return FILL if (value or "").lower() == "true" else ORIGINAL


def write_screen(memstick: Path, disc_id: str, screen: str) -> None:
    """Writes the screen choice into the game's own settings, every other line kept. A new file gets the controller
    mapping and the shaders first (KEPT). OSError is the caller's; the caller makes sure PPSSPP does not run."""
    path = game_config(memstick, disc_id)
    lines, bom = read_lines(path)
    if not path.is_file():
        bom = True                                      # as PPSSPP writes its files
        for name, section in KEPT:
            found = _section(read_lines(settings_path(memstick).with_name(name))[0], section)
            if found:
                lines += ([""] if lines else []) + found
    ini_set(lines, LAYOUT, STRETCH, "True" if screen == FILL else "False")
    write_lines(path, lines, bom)
