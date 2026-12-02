# SPDX-License-Identifier: GPL-3.0-or-later
"""The recording command (F8, F9, F10 and F11): the game that runs found in the emulator's command line, the video's name
from the game's title, what start, stop and screenshot say, and the notification. Never a real ffmpeg, window or notification."""

from __future__ import annotations

from pathlib import Path

from conftest import make_game

from bazzite_console_core import recording
from kytyps5_manager import APP_NAME, record


def _proc(tmp_path: Path) -> Path:
    proc = tmp_path / "proc"
    for pid, name, line in ((10, "kyty_launcher", b"kyty_launcher\0"),
                            (20, "kyty_emulator", b"kyty_emulator\0--fullscreen\0--game\0/games/a b/PPSA01325\0"),
                            (30, "bash", b"bash\0--game\0/games/other\0")):
        (proc / str(pid)).mkdir(parents=True)
        (proc / str(pid) / "comm").write_text(name + "\n")
        (proc / str(pid) / "stat").write_text(f"{pid} ({name}) S 1 0\n")
        (proc / str(pid) / "cmdline").write_bytes(line)
    return proc


def test_the_game_that_runs_is_read_from_the_emulators_command_line(tmp_path):
    proc = _proc(tmp_path)
    assert record.running_game(proc) == (20, Path("/games/a b/PPSA01325"))
    (proc / "20" / "cmdline").write_bytes(b"kyty_emulator\0--game\0")       # the option without a folder
    assert record.running_game(proc) is None
    (proc / "20" / "cmdline").unlink()
    assert record.running_game(proc) is None and record.running_game(tmp_path / "none") is None


def test_the_title_is_the_games_own_else_its_folders_name(tmp_path):
    make_game(tmp_path / "PPSA01325", "ASTRO's PLAYROOM")
    make_game(tmp_path / "bare")
    assert record.game_title(tmp_path / "PPSA01325") == "ASTRO's PLAYROOM"
    assert record.game_title(tmp_path / "bare") == "bare" and record.game_title(tmp_path / "gone") == "gone"


def test_the_windows_lines_name_the_installers_keys():
    """The lines in the window and install.sh give the same keys; the lines are for the KDE desktop only."""
    assert record.RECORD_KEYS == "F8 = 30 fps. F9 = 60 fps. F10 = Stop." and record.SHOT_KEYS == "F11."
    installer = (Path(record.__file__).resolve().parents[1] / "install.sh").read_text()
    for name, key in (("KEY_START", record.KEY_START), ("KEY_START_60", record.KEY_START_HIGH),
                      ("KEY_STOP", record.KEY_STOP), ("KEY_SHOT", record.KEY_SHOT)):
        assert f'{name}="{key}";' in installer
    assert record.keys_apply("KDE") and not record.keys_apply("GNOME") and not record.keys_apply("gamescope")
    assert not record.keys_apply("")


def _start(tmp_path, monkeypatch, alive: bool = True, game=(20, None), window=True, sound=True, error="", **more):
    """start() with a game that runs, its window and a fake ffmpeg: what it returned and the calls to ffmpeg."""
    make_game(tmp_path / "PPSA01325", "ASTRO's PLAYROOM")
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
    done = record.start(state=tmp_path / "state.json", videos=tmp_path / "Videos",
                        game=lambda: (game[0], tmp_path / "PPSA01325") if game else None,
                        window=lambda name: recording.Window("0xe0002f", name, name, 1280, 720) if window else None,
                        record=fake, sleep=lambda seconds: None, log=tmp_path / "recording.log", **more)
    return done, calls


def test_start_records_the_game_that_runs_into_videos(tmp_path, monkeypatch):
    (ok, text), calls = _start(tmp_path, monkeypatch)
    (window_id, path, log, state, watched, title, fps), = calls
    assert ok and window_id == "0xe0002f" and watched == 20 and title == "ASTRO's PLAYROOM" and fps == 30
    assert path.parent == tmp_path / "Videos" and path.name.startswith("ASTRO's PLAYROOM ") and path.suffix == ".mkv"
    assert state == tmp_path / "state.json" and log == tmp_path / "recording.log"
    assert text.startswith("Recording ASTRO's PLAYROOM at 30 frames a second to ") and text.endswith(".mkv.")
    (ok, text), calls = _start(tmp_path / "smooth", monkeypatch, fps=60)
    assert ok and calls[0][-1] == 60 and text.startswith("Recording ASTRO's PLAYROOM at 60 frames a second to ")


def test_start_says_what_is_missing(tmp_path, monkeypatch):
    assert _start(tmp_path / "a", monkeypatch, game=None) == ((False, record.NO_GAME), [])
    assert _start(tmp_path / "b", monkeypatch, window=False) == ((False, record.NO_WINDOW), [])
    done, _calls = _start(tmp_path / "c", monkeypatch, error="ffmpeg is not installed.")
    assert done == (False, "The recording was not started. ffmpeg is not installed.")
    (ok, text), _calls = _start(tmp_path / "d", monkeypatch, sound=False)
    assert ok and text.endswith("Without sound, because the sound output was not found.")
    (tmp_path / "e").mkdir()
    (tmp_path / "e" / "recording.log").write_text("Cannot open display :0\n")
    done, calls = _start(tmp_path / "e", monkeypatch, alive=False)             # ffmpeg ended at once
    assert done == (False, "The recording stopped at once. ffmpeg said: Cannot open display :0") and calls


def test_a_second_start_leaves_the_recording_that_runs(tmp_path, monkeypatch):
    taken = recording.Recording(99, tmp_path / "Videos" / "a.mkv", "A")
    monkeypatch.setattr(recording, "active", lambda state, *a: taken)
    ok, text = record.start(state=tmp_path / "state.json", game=lambda: 1 / 0)
    assert not ok and text.startswith("A recording already runs, to ") and text.endswith("a.mkv.")


def test_stop_says_where_the_video_is(tmp_path):
    video = tmp_path / "a.mkv"
    taken = recording.Recording(99, video, "A")
    assert record.stop(tmp_path / "s", end=lambda state: None) == (False, "No recording is running.")
    (tmp_path / "recording.log").write_text("No space left on device\n")
    assert record.stop(tmp_path / "s", end=lambda state: taken, log=tmp_path / "recording.log") == (
        False, "The recording was not saved. ffmpeg said: No space left on device")
    video.write_bytes(b"video")
    ok, text = record.stop(tmp_path / "s", end=lambda state: taken)
    assert ok and text.startswith("The recording was saved as ") and text.endswith("a.mkv.")


def _shot(tmp_path, game=True, window=True, error=""):
    make_game(tmp_path / "PPSA01325", "ASTRO's PLAYROOM")
    calls: list = []

    def take(window_id, path):
        if error:
            raise recording.RecordingError(error)
        calls.append((window_id, path))
    done = record.shot(pictures=tmp_path / "Pictures", game=lambda: (20, tmp_path / "PPSA01325") if game else None,
                       window=lambda name: recording.Window("0xe0002f", name, name, 1280, 720) if window else None,
                       take=take)
    return done, calls


def test_the_screenshot_goes_to_pictures_named_after_the_game(tmp_path):
    """With or without a recording: only the game and its window are asked."""
    (ok, text), ((window_id, path),) = _shot(tmp_path)
    assert ok and window_id == "0xe0002f" and path.parent == tmp_path / "Pictures"
    assert path.name.startswith("ASTRO's PLAYROOM ") and path.suffix == ".png"
    assert text.startswith("The screenshot was saved as ") and text.endswith(".png.")
    assert _shot(tmp_path / "a", game=False) == ((False, record.NO_GAME_SHOT), [])
    assert _shot(tmp_path / "b", window=False) == ((False, record.NO_WINDOW), [])
    assert _shot(tmp_path / "c", error="ffmpeg saved no picture.") == (
        (False, "The screenshot was not saved. ffmpeg saved no picture."), [])


def test_the_command_says_it_in_a_notification_and_the_log(tmp_path, monkeypatch, capsys):
    told: list = []
    tell = lambda *args: told.append(args)                                     # noqa: E731
    assert record.main(["record"], tell) == 2 and not told
    assert capsys.readouterr().err.strip() == record.USAGE
    assert record.main([], tell) == 2 and record.main(["start", "stop"], tell) == 2 and not told
    assert record.main(["start", "25"], tell) == 2 and record.main(["stop", "60"], tell) == 2 and not told
    rates: list = []
    monkeypatch.setattr(record, "start", lambda fps: (rates.append(fps), (True, "Recording One to ~/Videos/One.mkv."))[1])
    monkeypatch.setattr(record, "stop", lambda: (False, "No recording is running."))
    assert record.main(["start"], tell) == 0
    assert told[-1] == (APP_NAME, "Recording started", "Recording One to ~/Videos/One.mkv.", "media-record")
    assert record.main(["stop"], tell) == 1
    assert told[-1] == (APP_NAME, "Recording", "No recording is running.", "dialog-warning")
    monkeypatch.setattr(record, "stop", lambda: (True, "The recording was saved as ~/Videos/One.mkv."))
    assert record.main(["stop"], tell) == 0 and told[-1][1] == "Recording saved"
    assert record.main(["start", "60"], tell) == 0 and told[-1][1] == "Recording started" and rates == [30, 60]
    monkeypatch.setattr(record, "shot", lambda: (True, "The screenshot was saved as ~/Pictures/One.png."))
    assert record.main(["screenshot"], tell) == 0
    assert told[-1] == (APP_NAME, "Screenshot saved", "The screenshot was saved as ~/Pictures/One.png.", "camera-photo")
    monkeypatch.setattr(record, "shot", lambda: (False, record.NO_GAME_SHOT))
    assert record.main(["screenshot"], tell) == 1
    assert told[-1] == (APP_NAME, "Screenshot", record.NO_GAME_SHOT, "dialog-warning")
    assert record.main(["screenshot", "60"], tell) == 2
    log = (tmp_path / "data" / "ps5-kytyps5" / "ps5-kytyps5.log").read_text()
    assert "INFO Recording One to ~/Videos/One.mkv." in log and "ERROR No recording is running." in log
