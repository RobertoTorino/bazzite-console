# SPDX-License-Identifier: GPL-3.0-or-later
"""The recording command: the game that runs found in Vita3K's command line, and its title. What start, stop and
screenshot do and say is core's recorder (core/tests/test_recorder.py)."""

from __future__ import annotations

from pathlib import Path

from conftest import make_game

from vita3k_manager import APP_ID, APP_NAME, record


def _proc(tmp_path: Path, *processes: tuple[int, str, list[str]]) -> Path:
    """A stand-in /proc with *processes*: (number, name, command line)."""
    proc = tmp_path / "proc"
    for pid, name, line in processes:
        (proc / str(pid)).mkdir(parents=True)
        (proc / str(pid) / "comm").write_text(name + "\n")
        (proc / str(pid) / "stat").write_text(f"{pid} ({name}) S 1 0\n")
        (proc / str(pid) / "cmdline").write_bytes(b"".join(word.encode() + b"\0" for word in line))
    return proc


def test_the_recorder_is_the_apps(tmp_path):
    assert record.RECORDER.app_id == APP_ID and record.RECORDER.app_name == APP_NAME
    assert record.RECORDER.window_class == 'Vita3K' and record.main == record.RECORDER.main


def test_the_game_that_runs_is_read_from_vita3ks_command_line(tmp_path):
    proc = _proc(tmp_path, (10, "bash", ["bash", "-r", "PCSB99999"]),
                 (20, "vita3k.AppImage", ["/x/vita3k.AppImage", "--frontend", "sdl", "-r", "PCSB00001"]))
    assert record.running_game(proc) == (20, "PCSB00001")
    assert record.running_game(_proc(tmp_path / "own", (20, "vita3k.AppImage", ["/x/vita3k.AppImage"]))) is None
    assert record.playing(tmp_path / "none") is None


def test_the_title_is_the_games_own_else_its_folders_name(tmp_path):
    make_game(tmp_path / "fs", "Gravity Rush", "PCSB00001")
    assert record.game_title("PCSB00001", tmp_path / "fs") == "Gravity Rush"
    assert record.game_title("PCSB00002", tmp_path / "fs") == "PCSB00002"
