# SPDX-License-Identifier: GPL-3.0-or-later
"""Recording the game that runs in KytyPS5-Native, without the app's window: core's recorder, with the game found
in the emulator's own command line (--game) and its X11 window by the emulator's class (owner, 01-12-2026):

    python -m kytyps5_manager.record start       # record the game that runs, at 30 frames a second (F8)
    python -m kytyps5_manager.record start 60    # the same at 60 frames a second, for about twice the CPU time (F9)
    python -m kytyps5_manager.record stop        # stop and save the video (F10)
    python -m kytyps5_manager.record screenshot  # save a picture of the game that runs (F11)

The installer writes ~/.local/bin/ps5-kytyps5-record for it, and the suite's keys run it when KytyPS5-Native
has the game (core's record_keys.sh)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from bazzite_console_core import processes, recorder

from . import APP_ID, APP_NAME
from .games import read_param, title_of

MEMBER = "kyty_emulator"                # the emulator's process and its window's class, as emulator.MEMBER


def running_game(proc: Path = Path("/proc")) -> tuple[int, Path] | None:
    """The emulator's process and the folder of the game it runs, from its own command line (--game); None when
    no game runs or the line cannot be read. The app did not start every game itself (Steam, KytyPS5-Native's own
    window)."""
    for pid in processes.find(lambda comm, _folder: comm == MEMBER, proc):
        try:
            line = (proc / str(pid) / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        folder = line[line.index(b"--game") + 1] if b"--game" in line[:-1] else b""
        if folder:
            return pid, Path(os.fsdecode(folder))
    return None


def game_title(folder: Path) -> str:
    """The game's title from its param.json, else its folder's name."""
    try:
        text = (folder / "sce_sys" / "param.json").read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    return title_of(read_param(text)) or folder.name or "KytyPS5"


def playing(proc: Path = Path("/proc")) -> tuple[int, str] | None:
    """The emulator's process and the title of the game it runs, None when none runs."""
    found = running_game(proc)
    return None if found is None else (found[0], game_title(found[1]))


RECORDER = recorder.Recorder(APP_ID, APP_NAME, MEMBER, playing)
main = RECORDER.main


if __name__ == "__main__":
    sys.exit(main())
