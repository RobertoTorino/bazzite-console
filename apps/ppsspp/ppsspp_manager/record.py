# SPDX-License-Identifier: GPL-3.0-or-later
"""Recording the game that runs in PPSSPP, without the app's window: core's recorder, with the game found in
PPSSPP's own command line (the game after its options) and its X11 window by PPSSPP's class (owner, 02-12-2026:
every emulator manager records, as PS5 KytyPS5 Manager does):

    python -m ppsspp_manager.record start | start 60 | stop | screenshot

The installer writes ~/.local/bin/ps5-ppsspp-manager-record for it, and the suite's keys run it when PPSSPP has
the game (core's record_keys.sh). Only modules without Qt are loaded, so a key answers at once."""

from __future__ import annotations

import sys
from pathlib import Path

from bazzite_console_core import processes, recorder

from . import APP_ID, APP_NAME
from .games import pbp_part, read_disc, read_sfo

WINDOW = "PPSSPPSDL"                    # the class of PPSSPP's X11 window (owner's board, 02-12-2026)
PROCESS = "ppsspp.AppImage"             # the AppImage's own process, as emulator.is_ppsspp (emulator loads Qt)
PBP_HEAD = 1 << 16                      # bytes of an EBOOT.PBP read: its PARAM.SFO comes first, the game after it


def running_game(proc: Path = Path("/proc")) -> tuple[int, Path] | None:
    """PPSSPP's process and the game it runs, from its own command line; None when no game runs. The app did not
    start every game itself (Steam)."""
    for pid in processes.find(lambda comm, _folder: comm == PROCESS[:15], proc):
        game = recorder.last(recorder.command_line(pid, proc))
        if game:
            return pid, Path(game)
    return None


def pbp_title(path: Path) -> str:
    """The title in an EBOOT.PBP's PARAM.SFO, "" without one. Only its start is read, not the whole game into the
    memory the game needs (games.read_pbp reads it all)."""
    try:
        with path.open("rb") as file:
            sfo = read_sfo(pbp_part(file.read(PBP_HEAD), "PARAM.SFO") or b"")
    except OSError:
        return ""
    return " ".join(str(sfo.get("TITLE") or "").split())


def game_title(path: Path) -> str:
    """The game's title from its PARAM.SFO (in the disc image or the EBOOT.PBP), else the file's or folder's name."""
    if path.suffix.lower() == ".pbp":
        return pbp_title(path) or path.parent.name or "PPSSPP"
    game = read_disc(path)
    return (game.title if game else "") or path.stem or "PPSSPP"


def playing(proc: Path = Path("/proc")) -> tuple[int, str] | None:
    """PPSSPP's process and the title of the game it runs, None when none runs."""
    found = running_game(proc)
    return None if found is None else (found[0], game_title(found[1]))


RECORDER = recorder.Recorder(APP_ID, APP_NAME, WINDOW, playing)
main = RECORDER.main


if __name__ == "__main__":
    sys.exit(main())
