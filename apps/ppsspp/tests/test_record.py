# SPDX-License-Identifier: GPL-3.0-or-later
"""The recording command: the game that runs found in PPSSPP's command line, and its title. What start, stop and
screenshot do and say is core's recorder (core/tests/test_recorder.py)."""

from __future__ import annotations

from pathlib import Path

from conftest import make_disc, make_pbp

from ppsspp_manager import APP_ID, APP_NAME, record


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
    assert record.RECORDER.window_class == 'PPSSPPSDL' and record.main == record.RECORDER.main


def test_the_game_that_runs_is_read_from_ppssps_command_line(tmp_path):
    disc = make_disc(tmp_path / "games" / "Patapon.iso", "Patapon")
    proc = _proc(tmp_path, (10, "bash", ["bash", "/games/other.iso"]),
                 (20, "ppsspp.AppImage", ["/x/ppsspp.AppImage", "--fullscreen", "--pause-menu-exit", str(disc)]))
    assert record.running_game(proc) == (20, disc)
    assert record.playing(proc) == (20, "Patapon")
    assert record.playing(_proc(tmp_path / "own", (20, "ppsspp.AppImage", ["/x/ppsspp.AppImage"]))) is None
    assert record.playing(tmp_path / "none") is None


def test_the_title_is_the_games_own_else_the_files_name(tmp_path):
    assert record.game_title(make_disc(tmp_path / "a.iso", "Patapon")) == "Patapon"
    assert record.game_title(make_disc(tmp_path / "b.cso", "Lumines", cso=True)) == "Lumines"
    assert record.game_title(make_pbp(tmp_path / "GAME" / "Cave Story", "Cave Story+")) == "Cave Story+"
    (tmp_path / "Bare").mkdir()
    (tmp_path / "Bare" / "EBOOT.PBP").write_bytes(b"not a PBP")
    assert record.game_title(tmp_path / "Bare" / "EBOOT.PBP") == "Bare"
    assert record.game_title(tmp_path / "gone.iso") == "gone"
