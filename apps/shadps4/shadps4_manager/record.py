# SPDX-License-Identifier: GPL-3.0-or-later
"""Recording the game that runs in shadPS4, without the app's window: core's recorder, with the game found in
shadPS4's own command line (-g) and its X11 window by shadPS4's class (owner, 02-12-2026: every emulator manager
records, as PS5 KytyPS5 Manager does):

    python -m shadps4_manager.record start | start 60 | stop | screenshot

The installer writes ~/.local/bin/ps5-shadps4-manager-record for it, and the suite's keys run it when shadPS4 has
the game (core's record_keys.sh). Only modules without Qt are loaded, so a key answers at once."""

from __future__ import annotations

import sys
from pathlib import Path

from bazzite_console_core import processes, recorder

from . import APP_ID, APP_NAME
from .games import read_game
from .userdata import is_shadps4

WINDOW = "shadps4"                      # the class of shadPS4's X11 window (owner's board, 02-12-2026)


def running_game(proc: Path = Path("/proc")) -> tuple[int, Path] | None:
    """shadPS4's process and the eboot.bin it runs, from its own command line (-g); None when no game runs. The app
    did not start every game itself (Steam)."""
    for pid in processes.find(is_shadps4, proc):
        eboot = recorder.argument(recorder.command_line(pid, proc), "-g", "--game")
        if eboot:
            return pid, Path(eboot)
    return None


def game_title(eboot: Path) -> str:
    """The game's title from its param.sfo, else its folder's name."""
    game = read_game(eboot)
    return (game.title if game else "") or eboot.parent.name or "shadPS4"


def playing(proc: Path = Path("/proc")) -> tuple[int, str] | None:
    """shadPS4's process and the title of the game it runs, None when none runs."""
    found = running_game(proc)
    return None if found is None else (found[0], game_title(found[1]))


RECORDER = recorder.Recorder(APP_ID, APP_NAME, WINDOW, playing)
main = RECORDER.main


if __name__ == "__main__":
    sys.exit(main())
