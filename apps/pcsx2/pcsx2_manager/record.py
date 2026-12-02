# SPDX-License-Identifier: GPL-3.0-or-later
"""Recording the game that runs in PCSX2, without the app's window: core's recorder, with the game found in PCSX2's
own command line (the disc image after --) and its X11 window by PCSX2's class (owner, 02-12-2026: every emulator
manager records, as PS5 KytyPS5 Manager does):

    python -m pcsx2_manager.record start | start 60 | stop | screenshot

The installer writes ~/.local/bin/ps5-pcsx2-manager-record for it, and the suite's keys run it when PCSX2 has the
game (core's record_keys.sh). Only modules without Qt are loaded, so a key answers at once."""

from __future__ import annotations

import sys
from pathlib import Path

from bazzite_console_core import processes, recorder
from bazzite_console_core.platform import data_home

from . import APP_ID, APP_NAME, catalogue
from .games import read_disc
from .memcards import is_pcsx2

WINDOW = "pcsx2.AppImage"               # the class of PCSX2's X11 windows (owner's board, 02-12-2026)


def running_game(proc: Path = Path("/proc")) -> tuple[int, Path] | None:
    """PCSX2's process and the disc image it runs, from its own command line (after --); None when no game runs. The
    app did not start every game itself (Steam)."""
    for pid in processes.find(is_pcsx2, proc):
        line = recorder.command_line(pid, proc)
        disc = recorder.argument(line, "--") or recorder.last(line)
        if disc:
            return pid, Path(disc)
    return None


def game_title(disc: Path, titles_folder: Path | None = None) -> str:
    """The game's title as PCSX2 names it (its GameIndex.yaml beside the AppImage), else from the file's name."""
    folder = titles_folder or data_home() / APP_ID / "emulator" / "current"          # as emulator.appimage's folder
    game = read_disc(disc, catalogue.titles(folder))
    return (game.title if game else "") or disc.stem or "PCSX2"


def playing(proc: Path = Path("/proc")) -> tuple[int, str] | None:
    """PCSX2's process and the title of the game it runs, None when none runs."""
    found = running_game(proc)
    return None if found is None else (found[0], game_title(found[1]))


RECORDER = recorder.Recorder(APP_ID, APP_NAME, WINDOW, playing)
main = RECORDER.main


if __name__ == "__main__":
    sys.exit(main())
