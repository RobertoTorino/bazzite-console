# SPDX-License-Identifier: GPL-3.0-or-later
"""The recording command: the game that runs found in the emulator's command line, and its title. What start, stop
and screenshot do and say is core's recorder (core/tests/test_recorder.py)."""

from __future__ import annotations

from pathlib import Path

from conftest import make_game

from kytyps5_manager import APP_NAME, record


def _proc(tmp_path: Path) -> Path:
    proc = tmp_path / "proc"
    for pid, name, line in ((10, "kyty_launcher", b"kyty_launcher\0"),
                            (20, "kyty_emulator", b"kyty_emulator\0--fullscreen\0--game\0/games/a b/PPSA01325\0"),
                            (30, "bash", b"bash\0--game\0/games/other\0")):
        (proc / str(pid)).mkdir(parents=True)
        (proc / str(pid) / "comm").write_text(name + "\n")
        (proc / str(pid) / "stat").write_text(f"{pid} ({name}) S 1 0\n")
        (proc / str(pid) / "cmdline").write_bytes(line)
    return proc


def test_the_game_that_runs_is_read_from_the_emulators_command_line(tmp_path):
    proc = _proc(tmp_path)
    assert record.running_game(proc) == (20, Path("/games/a b/PPSA01325"))
    (proc / "20" / "cmdline").write_bytes(b"kyty_emulator\0--game\0")       # the option without a folder
    assert record.running_game(proc) is None
    (proc / "20" / "cmdline").unlink()
    assert record.running_game(proc) is None and record.running_game(tmp_path / "none") is None


def test_the_title_is_the_games_own_else_its_folders_name(tmp_path):
    make_game(tmp_path / "PPSA01325", "ASTRO's PLAYROOM")
    make_game(tmp_path / "bare")
    assert record.game_title(tmp_path / "PPSA01325") == "ASTRO's PLAYROOM"
    assert record.game_title(tmp_path / "bare") == "bare" and record.game_title(tmp_path / "gone") == "gone"


def test_the_recorder_gets_the_games_title_and_the_emulators_window(tmp_path):
    """playing() gives core's recorder the emulator's process and the game's title; the window is the emulator's
    class."""
    proc = _proc(tmp_path)
    make_game(tmp_path / "PPSA01325", "ASTRO's PLAYROOM")
    (proc / "20" / "cmdline").write_bytes(b"kyty_emulator\0--game\0" + str(tmp_path / "PPSA01325").encode() + b"\0")
    assert record.playing(proc) == (20, "ASTRO's PLAYROOM")
    (proc / "20" / "cmdline").unlink()
    assert record.playing(proc) is None
    assert record.RECORDER.app_id == "ps5-kytyps5" and record.RECORDER.app_name == APP_NAME
    assert record.RECORDER.window_class == "kyty_emulator" and record.main == record.RECORDER.main
