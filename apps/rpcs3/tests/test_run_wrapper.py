# SPDX-License-Identifier: GPL-3.0-or-later
"""The run wrapper (ps5-rpcs3-run) with a fake RPCS3 that prints its arguments and SDL's controller lists: Steam's
list of controllers to ignore replaced while a real controller is there, left alone otherwise; a game Steam starts on
a Wayland desktop opened through XWayland, so Steam's overlay works over it; unpacking when there is no fusermount;
the game started written into the app's log."""

from __future__ import annotations

import os
import re
import signal as signal_module
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

WRAPPER = Path(__file__).resolve().parents[1] / "ps5-rpcs3-run"

# /proc/bus/input/devices with Steam running (the PS5 shadPS4 Manager's, from the owner's board): a DualShock 4 on USB,
# its motion sensors and touchpad, and Steam's virtual controller.
DS4_AND_STEAM = """\
I: Bus=0003 Vendor=054c Product=09cc Version=8111
N: Name="Sony Interactive Entertainment Wireless Controller"
H: Handlers=event3 js0

I: Bus=0003 Vendor=054c Product=09cc Version=8111
N: Name="Sony Interactive Entertainment Wireless Controller Motion Sensors"
H: Handlers=event4

I: Bus=0003 Vendor=054c Product=09cc Version=8111
N: Name="Sony Interactive Entertainment Wireless Controller Touchpad"
H: Handlers=mouse0 event5

I: Bus=0003 Vendor=28de Product=11ff Version=0001
N: Name="Microsoft X-Box 360 pad 0"
H: Handlers=event14 js1
"""
STEAM_ONLY = DS4_AND_STEAM.split("\n\n")[-1]
STEAM_LIST = "0x054C/0x09CC"
# A game file that is there (the wrapper refuses one that is not, 03-11-2026), with a space in its path as before.
_GAMES = Path(tempfile.mkdtemp(prefix="ps5-wrapper-")) / "games"
GAME = str(_GAMES / "a b/PS3_GAME/USRDIR/EBOOT.BIN")
Path(GAME).parent.mkdir(parents=True)
Path(GAME).write_text("")
HDD_GAME = str(_GAMES / "dev_hdd0" / "game" / "NPUB30001" / "USRDIR" / "EBOOT.BIN")     # a game installed in RPCS3
Path(HDD_GAME).parent.mkdir(parents=True)
Path(HDD_GAME).write_text("")

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="a bash script for Linux")


def _printed(log: Path) -> dict[str, str]:
    """What the fake emulator printed, from the app's emulator log, where the wrapper writes it (owner, 26-11-2026):
    its own started and ended lines left out. The log is removed, so the next start has its own."""
    found = [re.fullmatch(r"\d\d-\d\d-\d{4} \d\d:\d\d:\d\d INFO (\w+)=(.*)", line)
             for line in log.read_text().splitlines()]
    log.unlink()
    return {match[1]: match[2] for match in found if match}


@pytest.fixture
def run(tmp_path):
    rpcs3 = tmp_path / "data" / "ps5-rpcs3-manager" / "emulator" / "current" / "rpcs3.AppImage"
    rpcs3.parent.mkdir(parents=True)
    rpcs3.write_text('#!/bin/sh\necho "args=$*"\necho "ignore=${SDL_GAMECONTROLLER_IGNORE_DEVICES-unset}"\n'
                     'echo "except=${SDL_GAMECONTROLLER_IGNORE_DEVICES_EXCEPT-unset}"\n'
                     'echo "qpa=${QT_QPA_PLATFORM-unset}"\necho "extract=${APPIMAGE_EXTRACT_AND_RUN-unset}"\n'
                     'echo "background=${SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS-unset}"\n')
    rpcs3.chmod(0o755)
    devices = tmp_path / "devices"
    fusermount = tmp_path / "bin"
    fusermount.mkdir()
    (fusermount / "fusermount3").write_text("#!/bin/sh\n")
    (fusermount / "fusermount3").chmod(0o755)

    def go(inputs: str, *args: str, path: str | None = None, **env: str) -> dict[str, str]:
        devices.write_text(inputs)
        environ = {k: v for k, v in os.environ.items()
                   if not k.startswith(("SDL_", "QT_", "APPIMAGE")) and
                   k not in ("SteamGameId", "WAYLAND_DISPLAY", "DISPLAY")}
        # Only the tools the wrapper needs, and the fake fusermount3 unless *path* says otherwise.
        tools = tmp_path / "tools"
        if not tools.exists():
            tools.mkdir()
            for name in ("awk", "sed", "dirname"):
                found = subprocess.run(["bash", "-c", f"command -v {name}"], capture_output=True, text=True)
                if found.stdout.strip():
                    (tools / name).symlink_to(found.stdout.strip())
        environ.update(XDG_DATA_HOME=str(tmp_path / "data"), PS5_INPUT_DEVICES=str(devices), GAMELOG_WAIT="0",
                       PATH=path if path is not None else f"{fusermount}:{tools}", **env)
        done = subprocess.run(["/bin/bash", str(WRAPPER), *args], capture_output=True, text=True, env=environ,
                              check=True)
        return _printed(tmp_path / "data" / "ps5-rpcs3-manager" / "emulator.log")
    return go


def test_started_by_steam_with_a_real_controller(run):
    out = run(DS4_AND_STEAM, "--no-gui", "--fullscreen", GAME, SDL_GAMECONTROLLER_IGNORE_DEVICES=STEAM_LIST,
              SDL_GAMECONTROLLER_IGNORE_DEVICES_EXCEPT="0x28DE/0x1205")
    assert out == {"args": f"--no-gui --fullscreen {GAME}", "ignore": "0x28DE/0x11FF", "except": "unset",
                   "qpa": "unset", "extract": "unset", "background": "1"}


def test_started_by_steam_with_only_steams_controller(run):
    out = run(STEAM_ONLY, "--no-gui", GAME, SDL_GAMECONTROLLER_IGNORE_DEVICES=STEAM_LIST)
    assert out["ignore"] == STEAM_LIST                                  # Steam's choice stands


def test_started_outside_steam(run):
    out = run(DS4_AND_STEAM)
    assert out == {"args": "", "ignore": "unset", "except": "unset", "qpa": "unset", "extract": "unset",
                   "background": "1"}


def test_started_on_a_wayland_desktop(run):
    desktop = {"WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0"}
    assert run(DS4_AND_STEAM, GAME, SteamGameId="3710761059", **desktop)["qpa"] == "xcb"
    assert run(DS4_AND_STEAM, GAME, **desktop)["qpa"] == "xcb"                              # Start game: the recording
    assert run(DS4_AND_STEAM, GAME, SteamGameId="1", DISPLAY=":0")["qpa"] == "unset"         # X11 only
    assert run(DS4_AND_STEAM, GAME, SteamGameId="1", QT_QPA_PLATFORM="wayland",
               **desktop)["qpa"] == "wayland"                                              # a choice of the user's


def test_without_fusermount_it_unpacks_itself(run, tmp_path):
    run(DS4_AND_STEAM)                                                  # makes the tools folder
    assert run(DS4_AND_STEAM, path=str(tmp_path / "tools"))["extract"] == "1"


def test_the_game_started_goes_to_the_apps_log(run, tmp_path):
    """One line in the app's log file, in its form, with the game's folder name (the disc's, or the installed
    game's ID; not its path) and from where; a start without a game (RPCS3's window, the firmware, the packages)
    says nothing."""
    import re
    log = tmp_path / "data" / "ps5-rpcs3-manager" / "ps5-rpcs3-manager.log"
    run(DS4_AND_STEAM)
    run(DS4_AND_STEAM, "--installfw", "/downloads/PS3UPDAT.PUP")
    run(DS4_AND_STEAM, "--installpkg", "/downloads/packages")                 # a folder of packages: no game
    run(DS4_AND_STEAM, "--headless", "--installpkg", "/downloads/a.pkg")      # one package, headless: no game
    assert not log.exists()
    run(DS4_AND_STEAM, "--no-gui", "--fullscreen", GAME, SteamGameId="3710761059")
    run(DS4_AND_STEAM, "--no-gui", HDD_GAME)
    run(STEAM_ONLY, "--no-gui", GAME, SteamGameId="3710761059")                 # no real controller: said
    lines = log.read_text().splitlines()
    assert [line[20:] for line in lines] == ["INFO Started a b from Steam, with a controller.",
                                             "INFO Started NPUB30001 from a terminal, with a controller.",
                                             "INFO Started a b from Steam, without a controller."]
    assert all(re.fullmatch(r"\d\d-\d\d-\d{4} \d\d:\d\d:\d\d", line[:19]) for line in lines)
    assert "/games/" not in log.read_text() and "EBOOT" not in log.read_text()


def test_not_installed(tmp_path):
    done = subprocess.run(["/bin/bash", str(WRAPPER), "--no-gui", GAME], capture_output=True, text=True,
                          env={**os.environ, "XDG_DATA_HOME": str(tmp_path)})
    assert done.returncode == 1 and "RPCS3 is not installed" in done.stderr


def test_a_game_that_is_gone_is_not_started(tmp_path):
    """A shortcut to a game renamed, moved or deleted (owner, 03-11-2026): the emulator is not started, the wrapper
    says so and ends with 1, so Steam sees the game end; without the app's Python, the words go to stderr alone."""
    appimage = tmp_path / "data" / "ps5-rpcs3-manager" / "emulator" / "current" / "rpcs3.AppImage"
    appimage.parent.mkdir(parents=True)
    appimage.write_text('#!/bin/sh\necho started\n')
    appimage.chmod(0o755)
    gone = tmp_path / "Games" / "gone.iso"
    done = subprocess.run(["/bin/bash", str(WRAPPER), "--no-gui", str(gone)], capture_output=True, text=True,
                          env={**os.environ, "XDG_DATA_HOME": str(tmp_path / "data"), "HOME": str(tmp_path),
                               "PS5_INPUT_DEVICES": str(tmp_path / "none")})
    assert done.returncode == 1 and "started" not in done.stdout
    assert "This game is no longer there" in done.stderr and str(gone) in done.stderr


def _emulator(tmp_path: Path, script: str) -> tuple[Path, dict[str, str]]:
    """A fake RPCS3 that runs *script*, and the wrapper's environment for it: the home folder in tmp_path."""
    appimage = tmp_path / "data" / "ps5-rpcs3-manager" / "emulator" / "current" / "rpcs3.AppImage"
    appimage.parent.mkdir(parents=True, exist_ok=True)
    appimage.write_text("#!/bin/bash\n" + script)
    appimage.chmod(0o755)
    environ = {k: v for k, v in os.environ.items() if not k.startswith(("SDL_", "QT_")) and k != "SteamGameId"}
    environ.update(XDG_DATA_HOME=str(tmp_path / "data"), HOME=str(tmp_path / "home"),
                   PS5_INPUT_DEVICES=str(tmp_path / "none"), GAMELOG_WAIT="0")
    return tmp_path / "data" / "ps5-rpcs3-manager" / "emulator.log", environ


def test_what_the_emulator_prints_goes_to_its_log(tmp_path):
    """Its output and errors in the app's emulator log (owner, 26-11-2026: the View logs tab shows it), between a
    started and an ended line in the app's form, with the home folder written as ~; a last line without a newline
    is ended before the wrapper's own. The wrapper ends with the emulator's exit code."""
    home = str(tmp_path / "home")
    log, environ = _emulator(tmp_path, f'echo "out {home}/x"\necho "error at {home}" >&2\n'
                                       f'echo "not {home}2"\nprintf "last"\nexit 3\n')
    (tmp_path / "home").mkdir()
    (tmp_path / "home" / "game").write_text("")
    done = subprocess.run(["/bin/bash", str(WRAPPER), f"{home}/game"], capture_output=True, text=True, env=environ)
    assert done.returncode == 3 and done.stdout == ""
    lines = log.read_text().splitlines()
    assert all(re.match(r"\d\d-\d\d-\d{4} \d\d:\d\d:\d\d (INFO|WARNING|ERROR) ", line) for line in lines)
    lines = [line[20:] for line in lines]
    assert lines[0] == "INFO RPCS3 started: ~/game"
    printed = ["INFO out ~/x", "ERROR error at ~", f"INFO not {home}2", "INFO last"]
    assert [line for line in lines if line in printed] == printed
    ended = next(i for i, line in enumerate(lines) if "RPCS3 ended" in line)
    assert re.fullmatch(r"WARNING RPCS3 ended \(exit code 3\) after \d+ s\.", lines[ended])
    assert lines.index("INFO last") < ended


def test_a_stop_is_passed_on(tmp_path):
    """Steam's stop (SIGTERM) and Ctrl+C in a terminal (SIGINT, passed on as SIGTERM) reach the emulator, which
    saves and ends as on any close; the wrapper waits for it and ends with its exit code."""
    for signal in (signal_module.SIGTERM, signal_module.SIGINT):
        log, environ = _emulator(tmp_path, 'trap "echo stopped; exit 5" TERM\necho ready\n'
                                           'while :; do sleep 0.05; done\n')
        log.unlink(missing_ok=True)
        wrapper = subprocess.Popen(["/bin/bash", str(WRAPPER)], env=environ, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL)
        deadline = time.monotonic() + 10
        while not (log.exists() and "ready" in log.read_text()) and time.monotonic() < deadline:
            time.sleep(0.05)
        wrapper.send_signal(signal)
        assert wrapper.wait(timeout=10) == 5
        assert any(line.endswith(" INFO stopped") for line in log.read_text().splitlines())
        assert re.search(r"WARNING RPCS3 ended \(exit code 5\) after \d+ s\.\n", log.read_text())


def test_the_log_turns_over_at_1_mb(tmp_path):
    """As the app's own log: at 1 MB the file becomes emulator.log.1 when a game starts, three older ones kept."""
    log, environ = _emulator(tmp_path, "echo new\n")
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("x" * 1_000_000)
    for number in (1, 2, 3):
        log.with_name(f"emulator.log.{number}").write_text(f"old {number}")
    subprocess.run(["/bin/bash", str(WRAPPER)], env=environ, capture_output=True, check=True)
    assert log.with_name("emulator.log.1").stat().st_size == 1_000_000
    assert [log.with_name(f"emulator.log.{n}").read_text() for n in (2, 3)] == ["old 1", "old 2"]
    assert " INFO new\n" in log.read_text() and len(log.read_text()) < 10_000     # a new file


def test_the_controller_works_without_the_focus(run):
    """The emulator's SDL passes the controller on while another window has the focus (owner, 01-12-2026, while
    recording); a value set stands."""
    assert run(DS4_AND_STEAM, GAME)["background"] == "1"
    assert run(DS4_AND_STEAM, GAME, SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS="0")["background"] == "0"
