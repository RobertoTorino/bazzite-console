# SPDX-License-Identifier: GPL-3.0-or-later
"""Recording the game that runs in RPCS3, without the app's window: core's recorder, with the game found in RPCS3's
own command line (the EBOOT.BIN after its options) and its X11 window by RPCS3's class (owner, 02-12-2026: every
emulator manager records, as PS5 KytyPS5 Manager does):

    python -m rpcs3_manager.record start | start 60 | stop | screenshot

The installer writes ~/.local/bin/ps5-rpcs3-manager-record for it, and the suite's keys run it when RPCS3 has the
game (core's record_keys.sh). Only modules without Qt are loaded, so a key answers at once."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from bazzite_console_core import processes, recorder

from . import APP_ID, APP_NAME
from .games import read_game

WINDOW = "RPCS3"                        # the class of RPCS3's X11 windows (owner's board, 02-12-2026)


def is_rpcs3(comm: str, folder: Path) -> bool:
    """Whether a process is RPCS3, as userdata.is_rpcs3 tells (userdata loads Qt): its AppImage starts usr/bin/rpcs3
    through the link AppRun.wrapped, so the process is called either, with rpcs3 as its program."""
    return comm == "rpcs3" or (comm == "AppRun.wrapped" and os.readlink(folder / "exe").endswith("/rpcs3"))


def running_game(proc: Path = Path("/proc")) -> tuple[int, Path] | None:
    """RPCS3's process and the EBOOT.BIN it runs, from its own command line; None when no game runs. The app did not
    start every game itself (Steam)."""
    for pid in processes.find(is_rpcs3, proc):
        eboot = recorder.last(recorder.command_line(pid, proc))
        if eboot:
            return pid, Path(eboot)
    return None


def game_title(eboot: Path) -> str:
    """The game's title from its PARAM.SFO (an installed game's, or a disc's in PS3_GAME), else its folder's name."""
    content = eboot.parent.parent
    game = read_game(content, disc=content.name == "PS3_GAME")
    return (game.title if game else "") or (content.parent if content.name == "PS3_GAME" else content).name or "RPCS3"


def playing(proc: Path = Path("/proc")) -> tuple[int, str] | None:
    """RPCS3's process and the title of the game it runs, None when none runs."""
    found = running_game(proc)
    return None if found is None else (found[0], game_title(found[1]))


RECORDER = recorder.Recorder(APP_ID, APP_NAME, WINDOW, playing)
main = RECORDER.main


if __name__ == "__main__":
    sys.exit(main())
