# SPDX-License-Identifier: GPL-3.0-or-later
"""A game's picture and sound recorded to a video file with ffmpeg (owner, 01-12-2026: Start and Stop for the
emulator managers, KytyPS5 Manager first, in a way that never costs the emulator its video memory; by hotkey, so no
app window has to be open while the game runs).

The picture is read from the game's X11 window (ffmpeg's x11grab with the window's ID) and encoded on the CPU
(libx264, ultrafast), so ffmpeg takes no video memory. Tried on the owner's board on 01-12-2026 with ASTRO's
PLAYROOM in KytyPS5-Native: the video memory in use stayed the same while recording, the game stayed at 60 frames a
second, and ffmpeg took about 90 MB of memory and a third of one CPU for a 1280x720 window, about 175 MB and two
thirds for 1920x1080. At 60 frames a second in the video that was about 127 MB and 0.56 CPU, and 181 MB and 1.2
CPUs, with the game still at 60. A grab of the whole Wayland screen is black, and ffmpeg's kmsgrab asks for root, so the game
must have its window through X11 (XWayland on a Wayland desktop): the run wrapper sees to that. The mouse pointer is
left out of the video.

The sound is what the default sound output plays (its monitor, through PipeWire's PulseAudio interface), so other
programs' sound is in the video too. Without pactl or a default output the video has no sound.

A recording runs by itself, so the program that started it can end: start() leaves a small shell beside ffmpeg and
a state file that names it, and stop(), from any program, reads that file. ffmpeg does not end when the game does
(the picture stops and the sound goes on), so the shell watches the game's process and stops ffmpeg with it. The
file is Matroska (.mkv), which stays playable when ffmpeg is cut off. ffmpeg is the first the kernel ends when
memory runs out (oom_score_adj), before the game. A video cut off so has no length in it, which an editor warns
about (owner, 01-12-2026: the kernel ended ffmpeg 39 seconds after Spectacle started beside TEKKEN 8), so the shell
then copies the video into a file with one and says so in a notification.

screenshot() saves one picture of the same window, with one ffmpeg frame (owner, 01-12-2026: the desktop's own
screenshot program takes too much memory beside a game). Standard library only."""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .platform import data_home

FPS = 30                                # frames a second in the video
FPS_HIGH = 60                           # and for a smoother video, at about twice the CPU time (owner, 01-12-2026)
THREADS = 4                             # the encoder's, so the game keeps the other CPUs
CRF = 18                                # libx264's quality: lower is sharper and larger; its own default is 23
# The picture's filters: cut to even sizes, then to the colors a player takes for a video of this size (BT.709) and
# labeled as such. Without it ffmpeg converts with BT.601 and writes no label, and the colors play back shifted.
PICTURE = ("crop=trunc(iw/2)*2:trunc(ih/2)*2,scale=out_color_matrix=bt709:out_range=tv,"
           "setparams=color_primaries=bt709:color_trc=bt709")
SOUND_BITRATE = "160k"
EXTENSION = ".mkv"
PICTURE_EXTENSION = ".png"              # a screenshot: nothing of the picture is lost
TIMEOUT = 10                            # s, for one xwininfo, pactl or xdg-user-dir call, and for a screenshot
STOP_WAIT = 10                          # s ffmpeg gets to close the file (it took under 3 on the board)
POLL = 0.1                              # s between two looks at a recording that is stopping
UNSAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')       # not in a file's name, also not on a FAT or NTFS drive
# A line of xwininfo -root -tree: the window's ID, its name, ("instance" "class") and its size and place
_WINDOW = re.compile(r'^\s*(0x[0-9a-fA-F]+) .*\("([^"]*)" "([^"]*)"\)\s+(\d+)x(\d+)[+-]')

Run = Callable[..., subprocess.CompletedProcess]


class RecordingError(Exception):
    pass


@dataclass(frozen=True)
class Window:
    id: str                             # as xwininfo and ffmpeg write it: 0xe0002f
    instance: str
    wm_class: str
    width: int
    height: int


def _output(command: list[str], run: Run) -> str:
    """What *command* printed, "" when it is missing, failed or took too long."""
    try:
        done = run(command, capture_output=True, text=True, timeout=TIMEOUT, check=False)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout if done.returncode == 0 else ""


def windows(text: str) -> list[Window]:
    """The windows with a class in what xwininfo -root -tree printed."""
    found = []
    for line in text.splitlines():
        match = _WINDOW.match(line)
        if match:
            found.append(Window(match[1], match[2], match[3], int(match[4]), int(match[5])))
    return found


def find_window(wm_class: str, run: Run = subprocess.run) -> Window | None:
    """The largest X11 window of the program with the class *wm_class* ("kyty_emulator"), None when it has none:
    the program does not run, its window goes through Wayland itself, or xwininfo is missing."""
    own = [w for w in windows(_output(["xwininfo", "-root", "-tree"], run))
           if wm_class in (w.instance, w.wm_class)]
    return max(own, key=lambda w: w.width * w.height, default=None)


def sound_source(run: Run = subprocess.run) -> str:
    """The source that carries what the default sound output plays (its monitor), "" when it cannot be asked."""
    sink = _output(["pactl", "get-default-sink"], run).strip()
    return f"{sink}.monitor" if sink else ""


def _user_folder(key: str, name: str, run: Run) -> Path:
    """One of the user's folders, as the desktop names it (xdg-user-dir), else *name* in the home folder."""
    folder = _output(["xdg-user-dir", key], run).strip()
    if folder and Path(folder) != Path.home():      # xdg-user-dir gives the home folder when none is set
        return Path(folder)
    return Path.home() / name


def videos_home(run: Run = subprocess.run) -> Path:
    """The user's Videos folder, as the desktop names it (xdg-user-dir), else Videos in the home folder."""
    return _user_folder("VIDEOS", "Videos", run)


def pictures_home(run: Run = subprocess.run) -> Path:
    """The user's Pictures folder, as the desktop names it, else Pictures in the home folder."""
    return _user_folder("PICTURES", "Pictures", run)


def file_name(title: str, when: time.struct_time | None = None, extension: str = EXTENSION) -> str:
    """A video's name: the game's title, the date and the time, as "ASTRO's PLAYROOM 01-12-2026 01.41.07.mkv"
    (a screenshot's with *extension*). What a file's name cannot hold is left out of the title."""
    clean = " ".join(UNSAFE.sub(" ", title).split()).strip(". ") or "Game"
    return f"{clean} {time.strftime('%d-%m-%Y %H.%M.%S', when or time.localtime())}{extension}"


def command(window: str, path: Path, display: str, sound: str = "", fps: int = FPS) -> list[str]:
    """The ffmpeg line: the window *window* on the X11 display *display*, with the sound source *sound* when there
    is one, into *path*, at *fps* frames a second. The picture is cut to even sizes, which the encoder asks, and its colors are BT.709."""
    line = ["ffmpeg", "-hide_banner", "-loglevel", "warning", "-nostdin", "-n",
            "-f", "x11grab", "-framerate", str(fps), "-draw_mouse", "0", "-thread_queue_size", "64",
            "-window_id", window, "-i", display]
    if sound:
        line += ["-f", "pulse", "-thread_queue_size", "1024", "-i", sound]
    line += ["-vf", PICTURE, "-c:v", "libx264", "-preset", "ultrafast", "-crf", str(CRF),
             "-pix_fmt", "yuv420p", "-threads", str(THREADS)]
    if sound:
        line += ["-c:a", "aac", "-b:a", SOUND_BITRATE]
    return [*line, str(path)]


# The shell beside ffmpeg: it starts ffmpeg (what it says goes to the log), marks it as the first to go when memory
# runs out, and stops it when the watched process (the game) is gone. SIGINT is ignored here and in sleep, so a
# SIGINT to the whole group reaches ffmpeg alone, which closes the file on it. The state file goes at the end.
# An ffmpeg that closed the file ends with 0 or 255. One that was killed (137 when memory ran out) left a video
# without its length: a copy of it gets one (0.3 s and 84 MB for a 70 MB video on the board, 01-12-2026) and takes
# its place, and a notification from *app* says the recording was cut off. The video is the line's last word.
SUPERVISOR = """state=$1; watched=$2; log=$3; app=$4; shift 4
trap '' INT
"$@" 2>"$log" &
recorder=$!
echo 1000 >"/proc/$recorder/oom_score_adj" 2>/dev/null
while kill -0 "$recorder" 2>/dev/null && [ -d "/proc/$watched" ]; do sleep 1; done
kill -INT "$recorder" 2>/dev/null
wait "$recorder"
status=$?
for video in "$@"; do :; done
if [ "$status" -gt 128 ] && [ "$status" -ne 255 ] && [ -s "$video" ]; then
    echo "ffmpeg was ended from outside (status $status), so the video was cut off." >>"$log"
    if ffmpeg -hide_banner -loglevel error -nostdin -y -i "$video" -map 0 -c copy -f matroska "$video.part" 2>>"$log"
    then mv -f "$video.part" "$video"
    else rm -f "$video.part"
    fi
    notify-send -a "$app" -i dialog-warning "Recording cut off" \
        "The system ended the recording. The video up to that moment was saved as ${video##*/}." 2>/dev/null
fi
rm -f "$state"
"""


@dataclass(frozen=True)
class Recording:
    """A recording that runs: its shell's process (the group's too), the video it writes and what it is named
    after."""
    pid: int
    path: Path
    title: str = ""
    sound: bool = True


def state_file(app_id: str) -> Path:
    """Where an app's running recording is kept: in the session's runtime folder, gone after a restart."""
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    return (Path(runtime) if runtime else data_home() / app_id) / f"{app_id}-recording.json"


def active(state: Path, proc: Path = Path("/proc")) -> Recording | None:
    """The recording *state* names when it still runs, else None. The process must be the recording's shell (its
    command line names the video), not another one that got its number later."""
    try:
        kept = json.loads(state.read_text(encoding="utf-8"))
        taken = Recording(int(kept["pid"]), Path(kept["path"]), str(kept.get("title", "")), bool(kept.get("sound")))
        line = (proc / str(taken.pid) / "cmdline").read_bytes().split(b"\0")
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return taken if os.fsencode(str(taken.path)) in line else None


def saved(path: Path) -> bool:
    """Whether the video is there, with something in it."""
    try:
        return path.stat().st_size > 0
    except OSError:
        return False


def said(log: Path) -> str:
    """The last line ffmpeg wrote, "" when it wrote none: why a recording ended by itself."""
    try:
        lines = [line.strip() for line in log.read_text(encoding="utf-8", errors="replace").splitlines()]
    except OSError:
        return ""
    return next((line for line in reversed(lines) if line), "")


def start(window: str, path: Path, log: Path, state: Path, watched: int, title: str = "",
          fps: int = FPS, display: str | None = None, sound: str | None = None,
          popen: Callable[..., object] = subprocess.Popen,
          which: Callable[[str], str | None] = shutil.which, app: str = "") -> Recording:
    """Starts recording the X11 window *window* into *path*, until stop() or until the process *watched* (the
    game) is gone, at *fps* frames a second; what ffmpeg says goes to *log*, and *state* names the recording for
    stop(). *display*: the X11
    display (None: this session's); *sound*: the sound source (None: the default output's monitor, "" for none);
    *app*: the name a notification about a recording that was cut off comes from.
    RecordingError when ffmpeg is missing, there is no X11 display or a folder cannot be made."""
    if not which("ffmpeg"):
        raise RecordingError("ffmpeg is not installed.")
    display = display or os.environ.get("DISPLAY", "")
    if not display:
        raise RecordingError("This session has no X11 display.")
    if sound is None:
        sound = sound_source()
    line = ["sh", "-c", SUPERVISOR, "sh", str(state), str(watched), str(log), app or title,
            *command(window, path, display, sound, fps)]
    try:
        for folder in (path.parent, log.parent, state.parent):
            folder.mkdir(parents=True, exist_ok=True)
        process = popen(line, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        start_new_session=True)
        taken = Recording(process.pid, path, title, bool(sound))
        state.write_text(json.dumps({"pid": taken.pid, "path": str(path), "title": title, "sound": taken.sound}),
                         encoding="utf-8")
    except OSError as error:
        raise RecordingError(str(error)) from error
    return taken


def stop(state: Path, wait: float = STOP_WAIT, proc: Path = Path("/proc"),
         killpg: Callable[[int, int], None] = os.killpg, sleep: Callable[[float], None] = time.sleep) -> Recording | None:
    """Stops the recording *state* names: ffmpeg closes the file first (SIGINT), and everything of the recording is
    ended at once when that takes too long. Returns the recording that was stopped, None when none ran."""
    taken = active(state, proc)
    if taken is None:
        state.unlink(missing_ok=True)                   # a file left by a recording that is gone
        return None
    try:
        killpg(taken.pid, signal.SIGINT)
        waited = 0.0
        while active(state, proc) is not None and waited < wait:
            sleep(POLL)
            waited += POLL
        if active(state, proc) is not None:
            killpg(taken.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    state.unlink(missing_ok=True)
    return taken


def screenshot_command(window: str, path: Path, display: str) -> list[str]:
    """The line for one picture of the X11 window *window* into *path*: one ffmpeg frame, without the mouse
    pointer. ffmpeg is the first the kernel ends when memory runs out, as a recording's is."""
    return ["sh", "-c", 'echo 1000 >"/proc/$$/oom_score_adj" 2>/dev/null; exec "$@"', "sh",
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-n", "-f", "x11grab", "-draw_mouse", "0",
            "-window_id", window, "-i", display, "-frames:v", "1", "-update", "1", str(path)]


def screenshot(window: str, path: Path, display: str | None = None, run: Run = subprocess.run,
               which: Callable[[str], str | None] = shutil.which) -> None:
    """Saves one picture of the X11 window *window* as *path* (tried on the board on 01-12-2026: 0.7 s and 79 MB
    of memory for that moment). RecordingError when ffmpeg is missing, there is no X11 display, the folder cannot
    be made or ffmpeg saved nothing, with what ffmpeg said."""
    if not which("ffmpeg"):
        raise RecordingError("ffmpeg is not installed.")
    display = display or os.environ.get("DISPLAY", "")
    if not display:
        raise RecordingError("This session has no X11 display.")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        done = run(screenshot_command(window, path, display), stdin=subprocess.DEVNULL, capture_output=True,
                   text=True, timeout=TIMEOUT, check=False)
    except (OSError, subprocess.SubprocessError) as error:
        raise RecordingError(str(error)) from error
    if done.returncode != 0 or not saved(path):
        said_last = next((line.strip() for line in reversed((done.stderr or "").splitlines()) if line.strip()), "")
        raise RecordingError(said_last or "ffmpeg saved no picture.")
