# SPDX-License-Identifier: GPL-3.0-or-later
"""Recording the game that runs in Vita3K, without the app's window: core's recorder, with the game found in
Vita3K's own command line (-r and the game's folder name) and its X11 window by Vita3K's class (owner, 02-12-2026:
every emulator manager records, as PS5 KytyPS5 Manager does):

    python -m vita3k_manager.record start | start 60 | stop | screenshot

The installer writes ~/.local/bin/ps5-vita3k-manager-record for it, and the suite's keys run it when Vita3K has
the game (core's record_keys.sh). Only modules without Qt are loaded, so a key answers at once."""

from __future__ import annotations

import sys
from pathlib import Path

from bazzite_console_core import processes, recorder

from . import APP_ID, APP_NAME, userdata
from .games import read_game

WINDOW = "Vita3K"                       # the class of Vita3K's X11 window (owner's board, 02-12-2026)
PROCESS = "vita3k.AppImage"             # the AppImage's own process, as emulator.is_vita3k (emulator loads Qt)


def running_game(proc: Path = Path("/proc")) -> tuple[int, str] | None:
    """Vita3K's process and the folder name of the game it runs, from its own command line (-r); None when no game
    runs. The app did not start every game itself (Steam)."""
    for pid in processes.find(lambda comm, _folder: comm == PROCESS[:15], proc):
        name = recorder.argument(recorder.command_line(pid, proc), "-r")
        if name:
            return pid, name
    return None


def game_title(name: str, vita_fs: Path | None = None) -> str:
    """The game's title from its param.sfo in the Vita FS (ux0/app/<name>), else its folder's name."""
    game = read_game((vita_fs or userdata.storage(userdata.config_dir())) / "ux0" / "app" / name)
    return (game.title if game else "") or name


def playing(proc: Path = Path("/proc")) -> tuple[int, str] | None:
    """Vita3K's process and the title of the game it runs, None when none runs."""
    found = running_game(proc)
    return None if found is None else (found[0], game_title(found[1]))


RECORDER = recorder.Recorder(APP_ID, APP_NAME, WINDOW, playing)
main = RECORDER.main


if __name__ == "__main__":
    sys.exit(main())
