# SPDX-License-Identifier: GPL-3.0-or-later
"""The recording command: the game that runs found in PCSX2's command line, and its title. What start, stop and
screenshot do and say is core's recorder (core/tests/test_recorder.py)."""

from __future__ import annotations

from pathlib import Path

from conftest import make_disc

from pcsx2_manager import APP_ID, APP_NAME, record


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
    assert record.RECORDER.window_class == 'pcsx2.AppImage' and record.main == record.RECORDER.main


def test_the_game_that_runs_is_read_from_pcsx2s_command_line(tmp_path):
    disc = make_disc(tmp_path / "games" / "Game (USA).iso")
    proc = _proc(tmp_path, (10, "bash", ["bash", "--", "/games/other.iso"]),
                 (20, "pcsx2-qt", ["/tmp/.mount_x/usr/bin/pcsx2-qt", "-nogui", "-fullscreen", "--", str(disc)]))
    assert record.running_game(proc) == (20, disc)
    assert record.playing(_proc(tmp_path / "own", (20, "pcsx2-qt", ["pcsx2-qt"]))) is None      # its own window
    assert record.playing(tmp_path / "none") is None


def test_the_title_is_pcsx2s_else_from_the_files_name(tmp_path):
    disc = make_disc(tmp_path / "games" / "Game (USA).iso")
    titles = tmp_path / "current"
    titles.mkdir()
    (titles / "GameIndex.yaml").write_text('SLUS-12345:\n  name: "Ratchet & Clank"\n')
    assert record.game_title(disc, titles) == "Ratchet & Clank"
    assert record.game_title(disc, tmp_path / "no titles") == "Game (USA)"
    assert record.game_title(tmp_path / "gone.iso", titles) == "gone"
