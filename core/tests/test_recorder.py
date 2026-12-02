# SPDX-License-Identifier: GPL-3.0-or-later
"""recorder, an emulator manager's recording command (F8, F9, F10 and F11): the video's name from the game's title,
what start, stop and screenshot say, the notification, ps5-record's questions and the keys record_keys.sh gives.
Never a real ffmpeg, window or notification."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from bazzite_console_core import recorder, recording

APP_ID, APP_NAME = "ps5-test", "PS5 Test Manager"
GAME = (20, "ASTRO's PLAYROOM")
RECORD_KEYS = Path(recorder.__file__).with_name("record_keys.sh")


@pytest.fixture
def made(tmp_path, monkeypatch) -> recorder.Recorder:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))
    return recorder.Recorder(APP_ID, APP_NAME, "the_emulator", lambda: GAME)


def test_the_windows_lines_name_the_keys_record_keys_gives():
    """The lines in a window and record_keys.sh give the same keys; the lines are for the KDE desktop only."""
    assert recorder.RECORD_KEYS == "F8 = 30 fps. F9 = 60 fps. F10 = Stop." and recorder.SHOT_KEYS == "F11."
    line = r"^(?:RECORD_KEYS_ALL=\")?(ps5-record-[a-z0-9-]+\.desktop)\|([^|]+)\|([^|]+)\|(F\d+)\|(\d+)\"?$"
    given = {words: key for _entry, _name, words, key, _number in re.findall(line, RECORD_KEYS.read_text(), re.M)}
    assert given == {"start": recorder.KEY_START, "start 60": recorder.KEY_START_HIGH, "stop": recorder.KEY_STOP,
                     "screenshot": recorder.KEY_SHOT}
    assert recorder.keys_apply("KDE") and not recorder.keys_apply("GNOME") and not recorder.keys_apply("gamescope")
    assert not recorder.keys_apply("")


def _start(made, tmp_path, monkeypatch, alive: bool = True, game=GAME, window=True, sound=True, error="", **more):
    """start() with a game that runs, its window and a fake ffmpeg: what it returned and the calls to ffmpeg."""
    calls: list = []
    running: list = []

    def fake(window_id, path, log, state, watched, title, fps, app):
        assert app == APP_NAME                                                 # a cut-off recording's notification
        if error:
            raise recording.RecordingError(error)
        calls.append((window_id, path, log, state, watched, title, fps))
        running.append(recording.Recording(99, path, title, sound))
        return running[0]
    monkeypatch.setattr(recording, "active", lambda state, *a: running[0] if running and alive else None)
    asked: list = []
    done = made.start(state=tmp_path / "state.json", videos=tmp_path / "Videos", game=lambda: game,
                      window=lambda name: (asked.append(name), recording.Window("0xe0002f", name, name, 1280, 720)
                                           if window else None)[1],
                      record=fake, sleep=lambda seconds: None, log=tmp_path / "recording.log", **more)
    assert asked in ([], ["the_emulator"])                                     # the emulator's window, by its class
    return done, calls


def test_start_records_the_game_that_runs_into_videos(made, tmp_path, monkeypatch):
    (ok, text), calls = _start(made, tmp_path, monkeypatch)
    (window_id, path, log, state, watched, title, fps), = calls
    assert ok and window_id == "0xe0002f" and watched == 20 and title == "ASTRO's PLAYROOM" and fps == 30
    assert path.parent == tmp_path / "Videos" and path.name.startswith("ASTRO's PLAYROOM ") and path.suffix == ".mkv"
    assert state == tmp_path / "state.json" and log == tmp_path / "recording.log"
    assert text.startswith("Recording ASTRO's PLAYROOM at 30 frames a second to ") and text.endswith(".mkv.")
    (ok, text), calls = _start(made, tmp_path / "smooth", monkeypatch, fps=60)
    assert ok and calls[0][-1] == 60 and text.startswith("Recording ASTRO's PLAYROOM at 60 frames a second to ")


def test_start_says_what_is_missing(made, tmp_path, monkeypatch):
    assert _start(made, tmp_path / "a", monkeypatch, game=None) == ((False, recorder.NO_GAME), [])
    assert _start(made, tmp_path / "b", monkeypatch, window=False) == ((False, recorder.NO_WINDOW), [])
    done, _calls = _start(made, tmp_path / "c", monkeypatch, error="ffmpeg is not installed.")
    assert done == (False, "The recording was not started. ffmpeg is not installed.")
    (ok, text), _calls = _start(made, tmp_path / "d", monkeypatch, sound=False)
    assert ok and text.endswith("Without sound, because the sound output was not found.")
    (tmp_path / "e").mkdir()
    (tmp_path / "e" / "recording.log").write_text("Cannot open display :0\n")
    done, calls = _start(made, tmp_path / "e", monkeypatch, alive=False)       # ffmpeg ended at once
    assert done == (False, "The recording stopped at once. ffmpeg said: Cannot open display :0") and calls


def test_a_second_start_leaves_the_recording_that_runs(made, tmp_path, monkeypatch):
    taken = recording.Recording(99, tmp_path / "Videos" / "a.mkv", "A")
    monkeypatch.setattr(recording, "active", lambda state, *a: taken)
    ok, text = made.start(state=tmp_path / "state.json", game=lambda: 1 / 0)
    assert not ok and text.startswith("A recording already runs, to ") and text.endswith("a.mkv.")


def test_stop_says_where_the_video_is(made, tmp_path):
    video = tmp_path / "a.mkv"
    taken = recording.Recording(99, video, "A")
    assert made.stop(tmp_path / "s", end=lambda state: None) == (False, "No recording is running.")
    (tmp_path / "recording.log").write_text("No space left on device\n")
    assert made.stop(tmp_path / "s", end=lambda state: taken, log=tmp_path / "recording.log") == (
        False, "The recording was not saved. ffmpeg said: No space left on device")
    video.write_bytes(b"video")
    ok, text = made.stop(tmp_path / "s", end=lambda state: taken)
    assert ok and text.startswith("The recording was saved as ") and text.endswith("a.mkv.")


def _shot(made, tmp_path, game=True, window=True, error=""):
    calls: list = []

    def take(window_id, path):
        if error:
            raise recording.RecordingError(error)
        calls.append((window_id, path))
    done = made.shot(pictures=tmp_path / "Pictures", game=lambda: GAME if game else None,
                     window=lambda name: recording.Window("0xe0002f", name, name, 1280, 720) if window else None,
                     take=take)
    return done, calls


def test_the_screenshot_goes_to_pictures_named_after_the_game(made, tmp_path):
    """With or without a recording: only the game and its window are asked."""
    (ok, text), ((window_id, path),) = _shot(made, tmp_path)
    assert ok and window_id == "0xe0002f" and path.parent == tmp_path / "Pictures"
    assert path.name.startswith("ASTRO's PLAYROOM ") and path.suffix == ".png"
    assert text.startswith("The screenshot was saved as ") and text.endswith(".png.")
    assert _shot(made, tmp_path / "a", game=False) == ((False, recorder.NO_GAME_SHOT), [])
    assert _shot(made, tmp_path / "b", window=False) == ((False, recorder.NO_WINDOW), [])
    assert _shot(made, tmp_path / "c", error="ffmpeg saved no picture.") == (
        (False, "The screenshot was not saved. ffmpeg saved no picture."), [])


def test_the_command_says_it_in_a_notification_and_the_log(made, tmp_path, monkeypatch, capsys):
    told: list = []
    tell = lambda *args: told.append(args)                                     # noqa: E731
    assert made.main(["record"], tell) == 2 and not told
    assert capsys.readouterr().err.strip() == "Usage: ps5-test-record start [60] | stop | screenshot"
    assert made.main([], tell) == 2 and made.main(["start", "stop"], tell) == 2 and not told
    assert made.main(["start", "25"], tell) == 2 and made.main(["stop", "60"], tell) == 2 and not told
    rates: list = []
    monkeypatch.setattr(recorder.Recorder, "start",
                        lambda self, fps: (rates.append(fps), (True, "Recording One to ~/Videos/One.mkv."))[1])
    monkeypatch.setattr(recorder.Recorder, "stop", lambda self: (False, "No recording is running."))
    assert made.main(["start"], tell) == 0
    assert told[-1] == (APP_NAME, "Recording started", "Recording One to ~/Videos/One.mkv.", "media-record")
    assert made.main(["stop"], tell) == 1
    assert told[-1] == (APP_NAME, "Recording", "No recording is running.", "dialog-warning")
    monkeypatch.setattr(recorder.Recorder, "stop", lambda self: (True, "The recording was saved as ~/Videos/One.mkv."))
    assert made.main(["stop"], tell) == 0 and told[-1][1] == "Recording saved"
    assert made.main(["start", "60"], tell) == 0 and told[-1][1] == "Recording started" and rates == [30, 60]
    monkeypatch.setattr(recorder.Recorder, "shot",
                        lambda self: (True, "The screenshot was saved as ~/Pictures/One.png."))
    assert made.main(["screenshot"], tell) == 0
    assert told[-1] == (APP_NAME, "Screenshot saved", "The screenshot was saved as ~/Pictures/One.png.",
                        "camera-photo")
    monkeypatch.setattr(recorder.Recorder, "shot", lambda self: (False, recorder.NO_GAME_SHOT))
    assert made.main(["screenshot"], tell) == 1
    assert told[-1] == (APP_NAME, "Screenshot", recorder.NO_GAME_SHOT, "dialog-warning")
    assert made.main(["screenshot", "60"], tell) == 2
    log = (tmp_path / "data" / APP_ID / f"{APP_ID}.log").read_text()
    assert "INFO Recording One to ~/Videos/One.mkv." in log and "ERROR No recording is running." in log


def test_ps5_records_questions_are_answered_without_a_word(tmp_path, monkeypatch, capsys):
    """running: whether the emulator runs a game; recording: whether this app's recording runs. Nothing is said,
    logged or shown."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))
    told: list = []
    playing = recorder.Recorder(APP_ID, APP_NAME, "the_emulator", lambda: GAME)
    idle = recorder.Recorder(APP_ID, APP_NAME, "the_emulator", lambda: None)
    assert playing.main(["running"], told.append) == 0 and idle.main(["running"], told.append) == 1
    assert idle.main(["recording"], told.append) == 1
    monkeypatch.setattr(recording, "active", lambda state, *a: recording.Recording(99, tmp_path / "a.mkv")
                        if state == idle.state_file() else None)
    assert idle.main(["recording"], told.append) == 0 and idle.main(["running", "now"], told.append) == 2
    assert not told and not (tmp_path / "data").exists() and capsys.readouterr().out == ""


def test_the_game_is_the_word_after_its_option(tmp_path):
    line = [b"/tmp/.mount_x/AppRun.wrapped", b"--no-gui", b"--fullscreen", b"-g", b"/games/a b/EBOOT.BIN"]
    assert recorder.argument(line, "-g", "--game") == "/games/a b/EBOOT.BIN"
    assert recorder.argument(line, "--game") == "" and recorder.argument([b"x", b"-g"], "-g") == ""
    assert recorder.argument([b"x", b"-g", b""], "-g") == ""
    (tmp_path / "20").mkdir()
    (tmp_path / "20" / "cmdline").write_bytes(b"emu\0-g\0/games/x\0")
    assert recorder.command_line(20, tmp_path) == [b"emu", b"-g", b"/games/x"]
    assert recorder.command_line(30, tmp_path) == []
