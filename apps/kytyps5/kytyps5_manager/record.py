# SPDX-License-Identifier: GPL-3.0-or-later
"""Recording the game that runs, without the app's window (owner, 01-12-2026: hotkeys, because an open window takes
memory the game needs):

    python -m kytyps5_manager.record start       # record the game that runs, at 30 frames a second (F8)
    python -m kytyps5_manager.record start 60    # the same at 60 frames a second, for about twice the CPU time (F9)
    python -m kytyps5_manager.record stop        # stop and save the video (F10)
    python -m kytyps5_manager.record screenshot  # save a picture of the game that runs (F11)

The installer writes ~/.local/bin/ps5-kytyps5-record for it and gives the four forms a hotkey on the KDE desktop.
start finds the game in the emulator's own command line (--game) and its X11 window, and starts ffmpeg on it
(core's recording). The video goes to the Videos folder, named after the game's title, the date and the time. The
recording stops with stop and when the game ends. screenshot saves one picture of the same window in the Pictures
folder, named the same way, with or without a recording (owner, 01-12-2026: the desktop's own screenshot program
takes too much memory beside a game). What happened is said in a desktop notification, here and in the
app's log. No Qt is loaded, so a hotkey answers at once."""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Callable
from pathlib import Path

from bazzite_console_core import applog, processes, recording
from bazzite_console_core.platform import notify, private

from . import APP_ID, APP_NAME
from .games import read_param, title_of

MEMBER = "kyty_emulator"                # the emulator's process and its window's class, as emulator.MEMBER
START_WAIT = 1.5                        # s after the start before it is said: an ffmpeg that fails does so at once
NO_GAME = "No game is running. Start a game first, then start the recording."
NO_WINDOW = ("The game's window was not found among the X11 windows. End the game and start it again from the app "
             "or from Steam.")
NO_GAME_SHOT = "No game is running. Start a game first, then take the screenshot."
USAGE = "Usage: ps5-kytyps5-record start [60] | stop | screenshot"
# The hotkeys install.sh gives the four forms on the KDE desktop (its KEY_START, KEY_START_60, KEY_STOP and
# KEY_SHOT), and the two lines the app's window shows for them under Installed version (owner, 02-12-2026)
KEY_START, KEY_START_HIGH, KEY_STOP, KEY_SHOT = "F8", "F9", "F10", "F11"
RECORD_KEYS = (f"{KEY_START} = {recording.FPS} fps. {KEY_START_HIGH} = {recording.FPS_HIGH} fps. "
               f"{KEY_STOP} = Stop.")
SHOT_KEYS = f"{KEY_SHOT}."


def keys_apply(desktop: str | None = None) -> bool:
    """Whether the hotkeys are there: on a KDE desktop, where install.sh gives them to KDE, not in Game Mode."""
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "") if desktop is None else desktop
    return "kde" in desktop.lower() and "gamescope" not in desktop.lower()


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


def log_file() -> Path:
    """What ffmpeg said during the last recording, beside the app's log."""
    return applog.log_file(APP_ID).parent / "recording.log"


def start(state: Path | None = None, videos: Path | None = None, game: Callable[[], tuple[int, Path] | None] = running_game,
          window=recording.find_window, record=recording.start, sleep: Callable[[float], None] = time.sleep,
          log: Path | None = None, fps: int = recording.FPS) -> tuple[bool, str]:
    """Records the game that runs, at *fps* frames a second: (whether it does, what to say)."""
    state = state or recording.state_file(APP_ID)
    log = log or log_file()
    taken = recording.active(state)
    if taken is not None:
        return False, f"A recording already runs, to {private(taken.path)}."
    found = game()
    if found is None:
        return False, NO_GAME
    pid, folder = found
    target = window(MEMBER)
    if target is None:
        return False, NO_WINDOW
    title = game_title(folder)
    path = (videos or recording.videos_home()) / recording.file_name(title)
    try:
        taken = record(target.id, path, log, state, pid, title, fps, app=APP_NAME)
    except recording.RecordingError as error:
        return False, f"The recording was not started. {private(str(error))}"
    sleep(START_WAIT)
    if recording.active(state) is None:
        return False, f"The recording stopped at once. ffmpeg said: {private(recording.said(log) or 'nothing')}"
    return True, (f"Recording {title} at {fps} frames a second to {private(path)}."
                  + ("" if taken.sound else " Without sound, because the sound output was not found."))


def stop(state: Path | None = None, end=recording.stop, log: Path | None = None) -> tuple[bool, str]:
    """Stops the recording that runs: (whether a video was saved, what to say)."""
    taken = end(state or recording.state_file(APP_ID))
    if taken is None:
        return False, "No recording is running."
    if recording.saved(taken.path):
        return True, f"The recording was saved as {private(taken.path)}."
    return False, f"The recording was not saved. ffmpeg said: {private(recording.said(log or log_file()) or 'nothing')}"


def shot(pictures: Path | None = None, game: Callable[[], tuple[int, Path] | None] = running_game,
         window=recording.find_window, take=recording.screenshot) -> tuple[bool, str]:
    """Saves a picture of the game that runs: (whether it was saved, what to say)."""
    found = game()
    if found is None:
        return False, NO_GAME_SHOT
    target = window(MEMBER)
    if target is None:
        return False, NO_WINDOW
    name = recording.file_name(game_title(found[1]), extension=recording.PICTURE_EXTENSION)
    path = (pictures or recording.pictures_home()) / name
    try:
        take(target.id, path)
    except recording.RecordingError as error:
        return False, f"The screenshot was not saved. {private(str(error))}"
    return True, f"The screenshot was saved as {private(path)}."


def main(argv: list[str] | None = None, tell=notify) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv not in (["start"], ["start", str(recording.FPS_HIGH)], ["stop"], ["screenshot"]):
        print(USAGE, file=sys.stderr)
        return 2
    applog.setup(APP_ID, private=True)
    if argv == ["screenshot"]:
        ok, text = shot()
        title, icon = ("Screenshot saved" if ok else "Screenshot"), "camera-photo"
    else:
        ok, text = stop() if argv == ["stop"] else start(fps=int(argv[1]) if argv[1:] else recording.FPS)
        title = ("Recording saved" if argv == ["stop"] else "Recording started") if ok else "Recording"
        icon = "media-record"
    (applog.logger(APP_ID).info if ok else applog.logger(APP_ID).error)(text)
    print(text, file=sys.stdout if ok else sys.stderr)
    tell(APP_NAME, title, text, icon if ok else "dialog-warning")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
