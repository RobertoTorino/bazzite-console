# SPDX-License-Identifier: GPL-3.0-or-later
"""An emulator manager's recording command, without the app's window (owner, 01-12-2026 for PS5 KytyPS5
Manager: hotkeys, because an open window takes memory the game needs; 02-12-2026: every emulator manager, with one
set of keys for all of them):

    python -m <package>.record start       # record the game that runs, at 30 frames a second (F8)
    python -m <package>.record start 60    # the same at 60 frames a second, for about twice the CPU time (F9)
    python -m <package>.record stop        # stop and save the video (F10)
    python -m <package>.record screenshot  # save a picture of the game that runs (F11)
    python -m <package>.record running     # exit 0 when the emulator runs a game, else 1, without a word
    python -m <package>.record recording   # exit 0 when this app's recording runs, else 1, without a word

Each app's installer writes ~/.local/bin/<app>-record for it. The keys belong to the suite, not to one app
(record_keys.sh): they run ps5-record, which asks each installed manager's command with running or recording
which one has the game, and gives the key to that one. start finds the game and the emulator's X11 window, and
starts ffmpeg on it (recording). The video goes to the Videos folder, named after the game's title, the date and
the time. The recording stops with stop and when the game ends. screenshot saves one picture of the same window in
the Pictures folder, named the same way, with or without a recording (owner, 01-12-2026: the desktop's own
screenshot program takes too much memory beside a game). What happened is said in a desktop notification, on the
terminal and in the app's log. No Qt is loaded, so a hotkey answers at once."""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import applog, recording
from .platform import notify, private

START_WAIT = 1.5                        # s after the start before it is said: an ffmpeg that fails does so at once
NO_GAME = "No game is running. Start a game first, then start the recording."
NO_WINDOW = ("The game's window was not found among the X11 windows. End the game and start it again from the app "
             "or from Steam.")
NO_GAME_SHOT = "No game is running. Start a game first, then take the screenshot."
# The hotkeys record_keys.sh gives the four forms on the KDE desktop (its KEY_START, KEY_START_60, KEY_STOP and
# KEY_SHOT), and the two lines an app's window shows for them under Installed version (owner, 02-12-2026)
KEY_START, KEY_START_HIGH, KEY_STOP, KEY_SHOT = "F8", "F9", "F10", "F11"
RECORD_KEYS = (f"{KEY_START} = {recording.FPS} fps. {KEY_START_HIGH} = {recording.FPS_HIGH} fps. "
               f"{KEY_STOP} = Stop.")
SHOT_KEYS = f"{KEY_SHOT}."
KEYS_TIP = ("The keys record the game that runs to a video in your Videos folder, with its sound. A screenshot goes "
            "to your Pictures folder. The keys also work while this window is closed")
FORMS = (["start"], ["start", str(recording.FPS_HIGH)], ["stop"], ["screenshot"])
PROBES = (["running"], ["recording"])   # ps5-record's questions, answered by the exit code alone

Game = Callable[[], "tuple[int, str] | None"]       # the emulator's process and the title of the game it runs


def keys_apply(desktop: str | None = None) -> bool:
    """Whether the hotkeys are there: on a KDE desktop, where the installer gives them to KDE, not in Game Mode."""
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "") if desktop is None else desktop
    return "kde" in desktop.lower() and "gamescope" not in desktop.lower()


@dataclass(frozen=True)
class Recorder:
    """One app's recording: *app_id* and *app_name* as the app's, *window_class* the class of the emulator's X11
    window, and *game* finds the game that runs (None when none runs). The app did not start every game itself
    (Steam, the emulator's own window), so *game* reads the emulator's own command line."""
    app_id: str
    app_name: str
    window_class: str
    game: Game

    @property
    def usage(self) -> str:
        return f"Usage: {self.app_id}-record start [{recording.FPS_HIGH}] | stop | screenshot"

    def log_file(self) -> Path:
        """What ffmpeg said during the last recording, beside the app's log."""
        return applog.log_file(self.app_id).parent / "recording.log"

    def state_file(self) -> Path:
        return recording.state_file(self.app_id)

    def start(self, state: Path | None = None, videos: Path | None = None, game: Game | None = None,
              window=recording.find_window, record=recording.start, sleep: Callable[[float], None] = time.sleep,
              log: Path | None = None, fps: int = recording.FPS) -> tuple[bool, str]:
        """Records the game that runs, at *fps* frames a second: (whether it does, what to say)."""
        state = state or self.state_file()
        log = log or self.log_file()
        taken = recording.active(state)
        if taken is not None:
            return False, f"A recording already runs, to {private(taken.path)}."
        found = (game or self.game)()
        if found is None:
            return False, NO_GAME
        pid, title = found
        target = window(self.window_class)
        if target is None:
            return False, NO_WINDOW
        path = (videos or recording.videos_home()) / recording.file_name(title)
        try:
            taken = record(target.id, path, log, state, pid, title, fps, app=self.app_name)
        except recording.RecordingError as error:
            return False, f"The recording was not started. {private(str(error))}"
        sleep(START_WAIT)
        if recording.active(state) is None:
            return False, f"The recording stopped at once. ffmpeg said: {private(recording.said(log) or 'nothing')}"
        return True, (f"Recording {title} at {fps} frames a second to {private(path)}."
                      + ("" if taken.sound else " Without sound, because the sound output was not found."))

    def stop(self, state: Path | None = None, end=recording.stop, log: Path | None = None) -> tuple[bool, str]:
        """Stops the recording that runs: (whether a video was saved, what to say)."""
        taken = end(state or self.state_file())
        if taken is None:
            return False, "No recording is running."
        if recording.saved(taken.path):
            return True, f"The recording was saved as {private(taken.path)}."
        return False, (f"The recording was not saved. ffmpeg said: "
                       f"{private(recording.said(log or self.log_file()) or 'nothing')}")

    def shot(self, pictures: Path | None = None, game: Game | None = None, window=recording.find_window,
             take=recording.screenshot) -> tuple[bool, str]:
        """Saves a picture of the game that runs: (whether it was saved, what to say)."""
        found = (game or self.game)()
        if found is None:
            return False, NO_GAME_SHOT
        target = window(self.window_class)
        if target is None:
            return False, NO_WINDOW
        path = (pictures or recording.pictures_home()) / recording.file_name(found[1],
                                                                             extension=recording.PICTURE_EXTENSION)
        try:
            take(target.id, path)
        except recording.RecordingError as error:
            return False, f"The screenshot was not saved. {private(str(error))}"
        return True, f"The screenshot was saved as {private(path)}."

    def probe(self, question: str, state: Path | None = None) -> bool:
        """ps5-record's question: whether this app's emulator runs a game ("running") or its recording runs
        ("recording")."""
        if question == "recording":
            return recording.active(state or self.state_file()) is not None
        return self.game() is not None

    def main(self, argv: list[str] | None = None, tell=notify) -> int:
        argv = sys.argv[1:] if argv is None else argv
        if argv in PROBES:
            return 0 if self.probe(argv[0]) else 1
        if argv not in FORMS:
            print(self.usage, file=sys.stderr)
            return 2
        applog.setup(self.app_id, private=True)
        if argv == ["screenshot"]:
            ok, text = self.shot()
            title, icon = ("Screenshot saved" if ok else "Screenshot"), "camera-photo"
        else:
            ok, text = self.stop() if argv == ["stop"] else self.start(fps=int(argv[1]) if argv[1:] else recording.FPS)
            title = ("Recording saved" if argv == ["stop"] else "Recording started") if ok else "Recording"
            icon = "media-record"
        (applog.logger(self.app_id).info if ok else applog.logger(self.app_id).error)(text)
        print(text, file=sys.stdout if ok else sys.stderr)
        tell(self.app_name, title, text, icon if ok else "dialog-warning")
        return 0 if ok else 1


def argument(line: list[bytes], *options: str) -> str:
    """The word after the first of *options* in a process's command line, "" when none is there: the game the
    emulator was started with."""
    names = [os.fsencode(option) for option in options]
    for n, word in enumerate(line[:-1]):
        if word in names and line[n + 1]:
            return os.fsdecode(line[n + 1])
    return ""


def last(line: list[bytes]) -> str:
    """The last word of a process's command line when it is not an option or the program itself, "" otherwise: the
    game, for an emulator that takes it after its options."""
    return os.fsdecode(line[-1]) if len(line) > 1 and line[-1] and not line[-1].startswith(b"-") else ""


def command_line(pid: int, proc: Path = Path("/proc")) -> list[bytes]:
    """A process's command line, word by word, [] when it cannot be read."""
    try:
        return (proc / str(pid) / "cmdline").read_bytes().rstrip(b"\0").split(b"\0")
    except OSError:
        return []
