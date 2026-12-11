# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared fixtures: ps5_core from the checkout, an offscreen QApplication, and a sandboxed home folder."""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# The PyQt6 modules the portal and its tests import later, imported before a widget exists: Python crashed when
# the garbage collector destroyed a leftover widget inside such an import (tools/tests/test_qt_imports.py).
for module in ("QtDBus", "QtMultimedia", "QtMultimediaWidgets", "QtNetwork", "QtTest"):
    try:
        importlib.import_module(f"PyQt6.{module}")
    except ImportError:                 # not in this environment: the code that imports it says so
        pass

SUITE = Path(__file__).resolve().parents[2]      # the suite: the repository
sys.path.insert(0, str(SUITE / "core"))         # the release bundles core; in the checkout it is at the root


@pytest.fixture(scope="session")
def qapp():
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture(autouse=True)
def same_folder_after():
    """The tests' process is back in its folder after every test: the portal's restart moves to the launcher's
    folder (os.chdir), which is in the test's temp folder here, and that folder goes when the test passed
    (./test.sh keeps no files of a test that passed), so the next test stood in a folder that was gone."""
    start = os.getcwd()
    yield
    os.chdir(start)


@pytest.fixture
def home(tmp_path, monkeypatch):
    """HOME and XDG folders inside tmp_path, so detect paths like ~/.local/bin/x resolve there."""
    home = tmp_path / "home"
    (home / ".local" / "bin").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_DATA_HOME", str(home / ".local" / "share"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / ".config"))
    return home


@pytest.fixture
def settings_dir(tmp_path, qapp):
    """QSettings files in tmp_path."""
    from PyQt6.QtCore import QSettings
    for fmt in (QSettings.Format.NativeFormat, QSettings.Format.IniFormat):
        QSettings.setPath(fmt, QSettings.Scope.UserScope, str(tmp_path / "settings"))
    return tmp_path / "settings"


@pytest.fixture(autouse=True)
def desktop(tmp_path, monkeypatch):
    """The Desktop folder inside tmp_path for every test: the portal removes app icons from the Desktop."""
    import ps5_portal.desktop_icons as desktop_icons
    folder = tmp_path / "Desktop"
    folder.mkdir()
    monkeypatch.setattr(desktop_icons, "desktop_dir", lambda: folder)
    return folder


@pytest.fixture(autouse=True)
def no_session_bus(monkeypatch):
    """R3's keyboard never reaches the desktop's real KWin: it would change the keyboard mode of the machine the tests
    run on. A test that wants KWin gives the keyboard a fake bus."""
    from ps5_portal import keyboard

    def refuse(*_args):
        raise keyboard.KeyboardError("the tests have no session bus")
    monkeypatch.setattr(keyboard, "dbus_call", refuse)


@pytest.fixture(autouse=True)
def no_upower(monkeypatch):
    """The header's batteries are never read from the machine's UPower: no device, unless a test gives its own."""
    from ps5_portal import batteries
    monkeypatch.setattr(batteries, "dbus_call", lambda *_args: [])


@pytest.fixture(autouse=True)
def no_kwin_no_uinput(monkeypatch, tmp_path):
    """No test brings a real window to the front through KWin, or adds a mouse to the machine through uinput: KWin's
    calls fail, and the virtual mouse finds no device. A test that wants them gives the window fakes."""
    from ps5_portal import kwin, pointer

    def refuse(*_args):
        raise kwin.KWinError("the tests have no session bus")
    monkeypatch.setattr(kwin, "dbus_call", refuse)
    monkeypatch.setattr(pointer, "DEVICE", str(tmp_path / "no-uinput"))


class SilentPlayer:
    """Stands in for the music's player: it records what the portal asked and plays nothing."""

    def __init__(self):
        self.path = None
        self.playing = False
        self.calls: list[str] = []

    def set_track(self, path) -> None:
        self.path = path
        self.calls.append("track")

    def play(self) -> None:
        self.playing = True
        self.calls.append("play")

    def pause(self) -> None:
        self.playing = False
        self.calls.append("pause")

    def stop(self) -> None:
        self.playing = False
        self.calls.append("stop")


@pytest.fixture(autouse=True)
def silent_music(monkeypatch):
    """No test plays the portal's music on the machine the tests run on: a window's player is a SilentPlayer. A test
    of the player itself makes one from the class this returns."""
    from ps5_portal import music
    real = music.Player
    monkeypatch.setattr(music, "Player", SilentPlayer)
    return real


@pytest.fixture(autouse=True)
def no_machine_status(tmp_path, monkeypatch):
    """A window reads its status strip from empty folders, not from this machine's /sys and /proc: the scan of
    every process for the GPU's clients took half the time of the window tests. test_status.py gives the reader
    folders of its own."""
    import time

    from ps5_portal import status
    monkeypatch.setattr(status.Status.__init__, "__defaults__",
                        (tmp_path / "no-sys", tmp_path / "no-proc", time.monotonic))
