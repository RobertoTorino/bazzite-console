# SPDX-License-Identifier: GPL-3.0-or-later
"""recording: the game's X11 window found in xwininfo's list, the sound source, the video's name, the ffmpeg line
and a recording started and stopped through its state file, with a fake shell (never the real ffmpeg, a window or a
sound output)."""

from __future__ import annotations

import signal
import subprocess
import time
from pathlib import Path

import pytest

from bazzite_console_core import recording

# xwininfo -root -tree on the owner's board (01-12-2026) with ASTRO's PLAYROOM in KytyPS5-Native, shortened
TREE = """
xwininfo: Window id: 0x409 (the root window) (has no name)

  Root window id: 0x409 (the root window) (has no name)
  Parent window id: 0x0 (none)
     12 children:
     0x600001 "xsettingsd": ()  1x1+-1+-1  +-1+-1
     0x200004 (has no name): ()  8192x8192+0+0  +0+0
     0xe00031 "kyty": ("kyty_emulator" "kyty_emulator")  10x10+0+0  +0+0
     0xe0002f "[Fork build | Release] ASTRO's PLAYROOM ("x" "y"), PPSA01325, fps: 60": ("kyty_emulator" "kyty_emulator")  1280x720+320+157  +320+157
     0xa00003 "Other": ("other" "Other")  1920x1080+0+0  +0+0
     0x200001 (has no name): ()  1920x1080+0+0  +0+0
"""


def _run(answers: dict[str, str], calls: list | None = None):
    """A subprocess.run that answers by the program's name; a program not in *answers* is missing."""
    def run(command, **kwargs):
        if calls is not None:
            calls.append(command)
        if command[0] not in answers:
            raise FileNotFoundError(command[0])
        return subprocess.CompletedProcess(command, 0, stdout=answers[command[0]], stderr="")
    return run


def test_the_games_window_is_the_largest_of_its_class():
    found = recording.windows(TREE)
    assert [w.id for w in found] == ["0xe00031", "0xe0002f", "0xa00003"]       # windows without a class left out
    window = recording.find_window("kyty_emulator", _run({"xwininfo": TREE}))
    assert window == recording.Window("0xe0002f", "kyty_emulator", "kyty_emulator", 1280, 720)


def test_no_window_without_the_program_or_xwininfo():
    assert recording.find_window("rpcs3", _run({"xwininfo": TREE})) is None        # its window goes through Wayland
    assert recording.find_window("kyty_emulator", _run({})) is None                # xwininfo is missing

    def failed(command, **kwargs):
        return subprocess.CompletedProcess(command, 1, stdout=TREE, stderr="unable to open display")
    assert recording.find_window("kyty_emulator", failed) is None


def test_the_sound_source_is_the_default_outputs_monitor():
    calls: list = []
    run = _run({"pactl": "alsa_output.pci-0000_01_00.1.hdmi-stereo\n"}, calls)
    assert recording.sound_source(run) == "alsa_output.pci-0000_01_00.1.hdmi-stereo.monitor"
    assert calls == [["pactl", "get-default-sink"]]
    assert recording.sound_source(_run({})) == "" and recording.sound_source(_run({"pactl": "\n"})) == ""


def test_the_videos_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(recording.Path, "home", lambda: tmp_path)
    assert recording.videos_home(_run({"xdg-user-dir": f"{tmp_path}/Films\n"})) == tmp_path / "Films"
    assert recording.videos_home(_run({"xdg-user-dir": f"{tmp_path}\n"})) == tmp_path / "Videos"   # none set
    assert recording.videos_home(_run({})) == tmp_path / "Videos"
    calls: list = []
    assert recording.pictures_home(_run({"xdg-user-dir": f"{tmp_path}/Foto\n"}, calls)) == tmp_path / "Foto"
    assert calls == [["xdg-user-dir", "PICTURES"]] and recording.pictures_home(_run({})) == tmp_path / "Pictures"


def test_the_name_is_the_title_the_date_and_the_time():
    when = time.strptime("01-12-2026 01:41:07", "%d-%m-%Y %H:%M:%S")
    assert recording.file_name("ASTRO's PLAYROOM", when) == "ASTRO's PLAYROOM 01-12-2026 01.41.07.mkv"
    assert recording.file_name('TEKKEN™8: a/b\\c "x" <y>|?*', when) == "TEKKEN™8 a b c x y 01-12-2026 01.41.07.mkv"
    assert recording.file_name("..", when) == "Game 01-12-2026 01.41.07.mkv"
    assert recording.file_name("").startswith("Game ") and recording.file_name("").endswith(".mkv")
    assert recording.file_name("A", when, recording.PICTURE_EXTENSION) == "A 01-12-2026 01.41.07.png"


def test_the_ffmpeg_line_with_and_without_sound(tmp_path):
    out = tmp_path / "a.mkv"
    line = recording.command("0xe0002f", out, ":0", "sink.monitor")
    assert line == ["ffmpeg", "-hide_banner", "-loglevel", "warning", "-nostdin", "-n",
                    "-f", "x11grab", "-framerate", "30", "-draw_mouse", "0", "-thread_queue_size", "64",
                    "-window_id", "0xe0002f", "-i", ":0",
                    "-f", "pulse", "-thread_queue_size", "1024", "-i", "sink.monitor",
                    "-vf", "crop=trunc(iw/2)*2:trunc(ih/2)*2,scale=out_color_matrix=bt709:out_range=tv,"
                    "setparams=color_primaries=bt709:color_trc=bt709", "-c:v", "libx264", "-preset", "ultrafast",
                    "-crf", "18", "-pix_fmt", "yuv420p", "-threads", "4", "-c:a", "aac", "-b:a", "160k", str(out)]
    smooth = recording.command("0xe0002f", out, ":0", "sink.monitor", fps=60)
    assert smooth[smooth.index("-framerate") + 1] == "60" and [a for a, b in zip(line, smooth) if a != b] == ["30"]
    silent = recording.command("0x1", out, ":1")
    assert "pulse" not in silent and "aac" not in silent and silent[-1] == str(out)
    assert not any("vaapi" in part or "vulkan" in part for part in line)        # the CPU encodes: no video memory


class FakeProcess:
    pid = 4242


def _start(tmp_path, **kwargs):
    calls: list = []

    def popen(line, **kw):
        calls.append((line, kw))
        return FakeProcess()
    kwargs.setdefault("which", lambda name: f"/usr/bin/{name}")
    taken = recording.start("0xe0002f", tmp_path / "Videos" / "a.mkv", tmp_path / "data" / "recording.log",
                            tmp_path / "run" / "state.json", 777, "A Game", display=":0", sound="sink.monitor",
                            popen=popen, **kwargs)
    return taken, calls


def _alive(tmp_path, pid: int = 4242, video: str | None = None) -> Path:
    """A /proc with the recording's shell in it, as start() leaves it."""
    proc = tmp_path / "proc"
    (proc / str(pid)).mkdir(parents=True, exist_ok=True)
    video = video or str(tmp_path / "Videos" / "a.mkv")
    (proc / str(pid) / "cmdline").write_bytes(b"sh\0-c\0script\0sh\0ffmpeg\0" + video.encode() + b"\0")
    return proc


def test_start_leaves_a_shell_that_watches_the_game_and_a_state_file(tmp_path):
    taken, calls = _start(tmp_path)
    line, kw = calls[0]
    assert line[:4] == ["sh", "-c", recording.SUPERVISOR, "sh"]
    assert line[4:8] == [str(tmp_path / "run" / "state.json"), "777", str(tmp_path / "data" / "recording.log"),
                         "A Game"]                                             # no app named: the title
    assert line[8:] == recording.command("0xe0002f", tmp_path / "Videos" / "a.mkv", ":0", "sink.monitor")
    assert kw["stdin"] == subprocess.DEVNULL and kw["start_new_session"]       # a group of its own, for stop()
    assert (tmp_path / "Videos").is_dir() and (tmp_path / "data").is_dir()
    assert taken == recording.Recording(4242, tmp_path / "Videos" / "a.mkv", "A Game", True)
    _taken, calls = _start(tmp_path, fps=recording.FPS_HIGH)
    assert calls[0][0][8:] == recording.command("0xe0002f", tmp_path / "Videos" / "a.mkv", ":0", "sink.monitor", 60)
    assert _start(tmp_path, app="An App")[1][0][0][7] == "An App"
    assert recording.active(tmp_path / "run" / "state.json", _alive(tmp_path)) == taken


def test_the_shell_stops_ffmpeg_when_the_game_is_gone_and_marks_it_first_to_go():
    """The script's lines, as the board ran them (01-12-2026): the real thing is tried there, not here."""
    script = recording.SUPERVISOR
    assert "trap '' INT" in script and 'echo 1000 >"/proc/$recorder/oom_score_adj"' in script
    assert '[ -d "/proc/$watched" ]' in script and 'kill -INT "$recorder"' in script and 'rm -f "$state"' in script


def test_start_says_what_is_missing(tmp_path, monkeypatch):
    with pytest.raises(recording.RecordingError, match="ffmpeg is not installed"):
        _start(tmp_path, which=lambda name: None)
    monkeypatch.delenv("DISPLAY", raising=False)
    with pytest.raises(recording.RecordingError, match="no X11 display"):
        recording.start("0x1", tmp_path / "a.mkv", tmp_path / "log", tmp_path / "state", 1, sound="",
                        popen=lambda *a, **k: FakeProcess(), which=lambda name: "/usr/bin/ffmpeg")

    def refused(line, **kw):
        raise PermissionError("no")
    with pytest.raises(recording.RecordingError, match="no"):
        recording.start("0x1", tmp_path / "a.mkv", tmp_path / "log", tmp_path / "state", 1, display=":0", sound="",
                        popen=refused, which=lambda name: "/usr/bin/ffmpeg")
    assert not (tmp_path / "state").exists()


def test_no_recording_is_active_without_its_shell(tmp_path):
    state = tmp_path / "run" / "state.json"
    assert recording.active(state) is None                                     # no file
    _start(tmp_path)
    assert recording.active(state, tmp_path / "none") is None                  # the shell is gone
    other = _alive(tmp_path, video="/somewhere/else.mkv")                      # another process got its number
    assert recording.active(state, other) is None
    state.write_text("not json")
    assert recording.active(state, _alive(tmp_path)) is None


def test_stop_lets_ffmpeg_close_the_file(tmp_path):
    state = tmp_path / "run" / "state.json"
    taken, _calls = _start(tmp_path)
    proc = _alive(tmp_path)
    sent: list = []

    def killpg(group, number):
        sent.append((group, number))
        (proc / "4242" / "cmdline").unlink()                                   # the recording ends on it
    assert recording.stop(state, proc=proc, killpg=killpg, sleep=lambda s: None) == taken
    assert sent == [(4242, signal.SIGINT)] and not state.exists()
    assert recording.stop(state, proc=proc, killpg=killpg) is None and len(sent) == 1      # none runs now


def test_stop_ends_a_recording_that_does_not_listen(tmp_path):
    state = tmp_path / "run" / "state.json"
    taken, _calls = _start(tmp_path)
    sent: list = []
    stopped = recording.stop(state, wait=0.3, proc=_alive(tmp_path), killpg=lambda group, number: sent.append(number),
                             sleep=lambda s: None)
    assert stopped == taken and sent == [signal.SIGINT, signal.SIGKILL] and not state.exists()


def test_stop_removes_a_state_file_left_behind(tmp_path):
    state = tmp_path / "run" / "state.json"
    _start(tmp_path)
    assert recording.stop(state, proc=tmp_path / "none", killpg=lambda *a: 1 / 0) is None and not state.exists()


def test_saved_and_what_ffmpeg_said(tmp_path):
    video, log = tmp_path / "a.mkv", tmp_path / "recording.log"
    assert not recording.saved(video) and recording.said(log) == ""
    video.write_bytes(b"")
    assert not recording.saved(video)
    video.write_bytes(b"video")
    log.write_text("first\n[in#0/x11grab] Failed to translate xcb geometry\n\n")
    assert recording.saved(video) and recording.said(log) == "[in#0/x11grab] Failed to translate xcb geometry"


def test_the_state_file_is_in_the_sessions_runtime_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))
    assert recording.state_file("ps5-x") == tmp_path / "run" / "ps5-x-recording.json"
    monkeypatch.delenv("XDG_RUNTIME_DIR")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    assert recording.state_file("ps5-x") == tmp_path / "data" / "ps5-x" / "ps5-x-recording.json"


def _killed(tmp_path, ffmpeg: str) -> tuple[Path, Path, str]:
    """The real shell with a fake ffmpeg (*ffmpeg*: its script) and notify-send: the video, the log and what was
    notified, after a recording whose ffmpeg writes a video and ends as the script says."""
    tools = tmp_path / "bin"
    tools.mkdir()
    (tools / "ffmpeg").write_text("#!/bin/sh\n" + ffmpeg)
    (tools / "notify-send").write_text(f'#!/bin/sh\necho "$*" >>"{tmp_path}/told"\n')
    for tool in tools.iterdir():
        tool.chmod(0o755)
    video, log, state = tmp_path / "a b.mkv", tmp_path / "recording.log", tmp_path / "state.json"
    state.write_text("{}")
    subprocess.run(["sh", "-c", recording.SUPERVISOR, "sh", str(state), "1", str(log), "An App", "ffmpeg", str(video)],
                   env={"PATH": f"{tools}:/usr/bin:/bin"}, timeout=20, check=True)
    assert not state.exists()
    told = (tmp_path / "told").read_text() if (tmp_path / "told").exists() else ""
    return video, log, told


def test_a_video_that_was_cut_off_gets_its_length_and_is_said(tmp_path):
    """ffmpeg killed while it records (as the kernel does when memory runs out): the shell copies the video with
    ffmpeg, the copy takes its place and a notification names the video without its folder."""
    video, log, told = _killed(tmp_path, 'for last; do :; done\n'
                               'case " $* " in *" -c copy "*) echo repaired >"$last"; exit 0 ;; esac\n'
                               'echo cut >"$last"; kill -KILL $$\n')
    assert video.read_text() == "repaired\n" and not Path(f"{video}.part").exists()
    assert "status 137" in log.read_text()
    assert told.startswith("-a An App -i dialog-warning Recording cut off ") and told.strip().endswith("as a b.mkv.")
    assert str(tmp_path) not in told


def test_a_video_that_cannot_be_copied_stays_as_it_is(tmp_path):
    video, _log, told = _killed(tmp_path, 'for last; do :; done\n'
                                'case " $* " in *" -c copy "*) echo half >"$last"; exit 1 ;; esac\n'
                                'echo cut >"$last"; kill -KILL $$\n')
    assert video.read_text() == "cut\n" and not Path(f"{video}.part").exists() and "Recording cut off" in told


def test_a_recording_that_closed_its_file_is_left_alone(tmp_path):
    """ffmpeg ends with 255 after SIGINT and with 0 by itself: no copy and no notification."""
    for number, status in enumerate((255, 0)):
        video, log, told = _killed(tmp_path / str(number) if (tmp_path / str(number)).mkdir() is None else tmp_path,
                                   f'for last; do :; done\necho whole >"$last"; exit {status}\n')
        assert video.read_text() == "whole\n" and told == "" and log.read_text() == ""


def test_the_screenshot_is_one_frame_of_the_window(tmp_path):
    out = tmp_path / "Pictures" / "a.png"
    calls: list = []

    def run(command, **kwargs):
        calls.append((command, kwargs))
        out.write_bytes(b"png")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")
    recording.screenshot("0xe0002f", out, ":0", run, which=lambda name: f"/usr/bin/{name}")
    (line, kwargs), = calls
    assert line[:4] == ["sh", "-c", 'echo 1000 >"/proc/$$/oom_score_adj" 2>/dev/null; exec "$@"', "sh"]
    assert line[4:] == ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-n", "-f", "x11grab",
                        "-draw_mouse", "0", "-window_id", "0xe0002f", "-i", ":0", "-frames:v", "1", "-update", "1",
                        str(out)]
    assert kwargs["timeout"] == recording.TIMEOUT and kwargs["stdin"] == subprocess.DEVNULL


def test_the_screenshot_says_what_went_wrong(tmp_path, monkeypatch):
    out = tmp_path / "a.png"
    failed = lambda command, **kw: subprocess.CompletedProcess(command, 1, "", "x\nCannot open display :9\n\n")  # noqa: E731
    with pytest.raises(recording.RecordingError, match="Cannot open display :9"):
        recording.screenshot("0x1", out, ":9", failed, which=lambda name: "/usr/bin/ffmpeg")
    nothing = lambda command, **kw: subprocess.CompletedProcess(command, 0, "", "")                       # noqa: E731
    with pytest.raises(recording.RecordingError, match="ffmpeg saved no picture"):
        recording.screenshot("0x1", out, ":0", nothing, which=lambda name: "/usr/bin/ffmpeg")
    with pytest.raises(recording.RecordingError, match="ffmpeg is not installed"):
        recording.screenshot("0x1", out, ":0", nothing, which=lambda name: None)

    def slow(command, **kw):
        raise subprocess.TimeoutExpired(command, 10)
    with pytest.raises(recording.RecordingError):
        recording.screenshot("0x1", out, ":0", slow, which=lambda name: "/usr/bin/ffmpeg")
    monkeypatch.delenv("DISPLAY", raising=False)
    with pytest.raises(recording.RecordingError, match="no X11 display"):
        recording.screenshot("0x1", out, None, nothing, which=lambda name: "/usr/bin/ffmpeg")
