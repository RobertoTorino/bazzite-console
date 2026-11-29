# SPDX-License-Identifier: GPL-3.0-or-later
"""What the app writes in PPSSPP's settings (userdata.py): the notice of a newer release off, every other line as
PPSSPP wrote it (owner, 03-11-2026, from the earlier implementation's PS5 PPSSPP Manager)."""

from __future__ import annotations

from pathlib import Path

from ppsspp_manager import emulator, userdata


def test_prepare_turns_the_notice_off_and_keeps_the_rest(tmp_path):
    path = userdata.settings_path(tmp_path)
    assert userdata.prepare(tmp_path) == ["its notice of a newer release off"]      # no file yet: made
    assert path.read_text() == "[General]\nCheckForNewVersion = False\n"
    stamp = path.stat().st_mtime_ns
    assert userdata.prepare(tmp_path) == [] and path.stat().st_mtime_ns == stamp   # nothing to do: not written
    path.write_text("[General]\nFirstRun = False\ncheckfornewversion = True\nLanguage = en_US\n\n[Graphics]\n"
                    "VSync = False\n")
    assert userdata.prepare(tmp_path) == ["its notice of a newer release off"]
    assert path.read_text() == ("[General]\nFirstRun = False\nCheckForNewVersion = False\nLanguage = en_US\n\n"
                                "[Graphics]\nVSync = False\n")                      # in place, whatever its case
    path.write_text("[Graphics]\nVSync = False\n")
    userdata.prepare(tmp_path)
    assert path.read_text() == "[Graphics]\nVSync = False\n\n[General]\nCheckForNewVersion = False\n"


def test_the_byte_order_mark_ppsspp_writes_is_kept(tmp_path):
    """PPSSPP writes the file with a UTF-8 byte order mark: the first section is still found behind it, and the
    mark stays."""
    path = userdata.settings_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text("\ufeff[General]\nFirstRun = False\n")
    assert userdata.prepare(tmp_path) == ["its notice of a newer release off"]
    assert path.read_text() == "\ufeff[General]\nFirstRun = False\nCheckForNewVersion = False\n"
    assert userdata.read_lines(path) == (["[General]", "FirstRun = False", "CheckForNewVersion = False"], True)


def test_ini_lines():
    lines = ["[General]", "A = 1", "", "[Other]", "B = 2"]
    assert userdata.ini_value(lines, "general", "a") == "1" and userdata.ini_value(lines, "General", "B") is None
    userdata.ini_set(lines, "General", "C", "3")
    assert lines == ["[General]", "A = 1", "C = 3", "", "[Other]", "B = 2"]           # after the section's last line


def test_ppsspp_running_sees_the_appimages_process(tmp_path):
    proc = tmp_path / "proc"
    for pid, comm, state in (("10", "steam", "S"), ("11", "ppsspp.AppImage", "Z")):
        (proc / pid).mkdir(parents=True)
        (proc / pid / "comm").write_text(comm + "\n")
        (proc / pid / "stat").write_text(f"{pid} ({comm}) {state} 1 1 1\n")
    assert not emulator.running(proc)                                                # a zombie does not count
    (proc / "11" / "stat").write_text("11 (ppsspp.AppImage) S 1 1 1\n")
    assert emulator.running(proc)
    assert not emulator.running(Path("/nonexistent"))


def test_a_games_screen_setting(tmp_path):
    """The Screen setting (owner, 29-11-2026) in the game's own settings: read as PPSSPP reads it, ppsspp.ini's
    while the game's file does not name it, [Graphics] while there is no layout section; written with every other
    line of an existing file kept, nothing brought along then."""
    system = tmp_path / "PSP" / "SYSTEM"
    system.mkdir(parents=True)
    assert userdata.read_screen(tmp_path, "ULUS10041") == userdata.ORIGINAL            # no file at all
    (system / "ppsspp.ini").write_text("[Graphics]\nDisplayStretch = True\n")
    assert userdata.read_screen(tmp_path, "ULUS10041") == userdata.FILL                # the old place
    game = system / "ULUS10041_ppsspp.ini"
    game.write_text("﻿[Graphics]\nInternalResolution = 2\n[DisplayLayout.Landscape]\nDisplayStretch = False\n",
                    encoding="utf-8")
    assert userdata.read_screen(tmp_path, "ULUS10041") == userdata.ORIGINAL            # the game's own first
    userdata.write_screen(tmp_path, "ULUS10041", userdata.FILL)
    assert game.read_text(encoding="utf-8") == ("﻿[Graphics]\nInternalResolution = 2\n"
                                                "[DisplayLayout.Landscape]\nDisplayStretch = True\n")
    assert userdata.read_screen(tmp_path, "ULUS10041") == userdata.FILL
