# SPDX-License-Identifier: GPL-3.0-or-later
"""Recording the game that runs in Xenia, without the app's window: core's recorder, with the game found in Xenia's
own command line (the game after its options) and its X11 window by Xenia's class (owner, 02-12-2026: every
emulator manager records, as PS5 KytyPS5 Manager does):

    python -m xenia_manager.record start | start 60 | stop | screenshot

The installer writes ~/.local/bin/ps5-xenia-manager-record for it, and the suite's keys run it when Xenia has the
game (core's record_keys.sh). Only modules without Qt are loaded, so a key answers at once."""

from __future__ import annotations

import sys
from pathlib import Path

from bazzite_console_core import processes, recorder

from . import APP_ID, APP_NAME
from .games import read_game

WINDOW = "Xenia.AppImage"               # the class of Xenia's X11 window (owner's board, 02-12-2026)
PROCESS = "xenia.AppImage"              # the AppImage's own process, as emulator.is_xenia (emulator loads Qt)


def running_game(proc: Path = Path("/proc")) -> tuple[int, Path] | None:
    """Xenia's process and the game it runs, from its own command line; None when no game runs. The app did not start
    every game itself (Steam)."""
    for pid in processes.find(lambda comm, _folder: comm == PROCESS[:15], proc):
        game = recorder.last(recorder.command_line(pid, proc))
        if game:
            return pid, Path(game)
    return None


def game_title(path: Path) -> str:
    """The game's title from the game itself, else the file's name."""
    game = read_game(path)
    return (game.title if game else "") or path.stem or "Xenia"


def playing(proc: Path = Path("/proc")) -> tuple[int, str] | None:
    """Xenia's process and the title of the game it runs, None when none runs."""
    found = running_game(proc)
    return None if found is None else (found[0], game_title(found[1]))


RECORDER = recorder.Recorder(APP_ID, APP_NAME, WINDOW, playing)
main = RECORDER.main


if __name__ == "__main__":
    sys.exit(main())
