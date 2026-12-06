# SPDX-License-Identifier: GPL-3.0-or-later
"""The window on folders made in a temp folder: the states before and after installing, the firmware's three parts,
the games in the table, the firmware and games installed through a fake Vita3K, the plan for Steam, installing
through the worker, Steam's shortcuts changed with a fake "close Steam", the Screen setting, the Log tab, and the blue
look of PS5 RPCS3 Manager's design."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QMessageBox

from conftest import install_firmware, make_game, write_vita3k_files

from bazzite_console_core import processes, steam
from vita3k_manager import APP_NAME, __version__, library, LOGO_PATH, emulator, shortcuts, style
from vita3k_manager.games import Game
from vita3k_manager.main_window import MainWindow


@pytest.fixture
def folders(tmp_path):
    vita_fs = tmp_path / "storage"
    config = write_vita3k_files(tmp_path / "Vita3K", str(vita_fs))
    make_game(vita_fs, "Two", "PCSE00002")
    steam_config = tmp_path / "Steam" / "userdata" / "1000" / "config"
    steam_config.mkdir(parents=True)
    run = tmp_path / "bin" / "ps5-vita3k-run"
    run.parent.mkdir()
    run.write_text("#!/bin/sh\n")
    log = tmp_path / "data" / "ps5-vita3k-manager" / "ps5-vita3k-manager.log"
    log.parent.mkdir(parents=True)
    return {"home": tmp_path / "emulator", "vita3k_config": config, "steam_dir": tmp_path / "Steam", "run": run,
            "log_path": log, "user_home": tmp_path, "drives": lambda: []}


@pytest.fixture(autouse=True)
def pinned_size(monkeypatch):
    """The AppImage _install() writes (empty) is the pinned build's size."""
    monkeypatch.setattr(emulator, "SIZE", 0)


def _install(home: Path) -> None:
    (home / emulator.VERSION).mkdir(parents=True)
    (home / emulator.VERSION / emulator.MEMBER).write_text("")
    (home / "current").symlink_to(emulator.VERSION)


def _fake_vita3k(run: Path, log: Path, body: str = "") -> None:
    """A run wrapper that writes its arguments to *log*, then runs *body* (shell)."""
    run.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n{body}\n')
    run.chmod(0o755)


def _wait(window, qapp) -> None:
    deadline = time.monotonic() + 10
    while window.worker.running and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    qapp.processEvents()


def _window(folders, **kwargs) -> MainWindow:
    closed = kwargs.pop("closed", [])
    kwargs.setdefault("devices", folders["user_home"] / "no-devices")         # no controller, no file
    kwargs.setdefault("newer_release", lambda: None)                         # never GitHub in a test
    kwargs.setdefault("vita3k_running", lambda: False)
    # Start game: Steam takes the address at once and the game runs (never the real Steam in a test)
    kwargs.setdefault("steam_play", lambda url, open_url, started: steam.play(
        url, open_url, lambda: True, ready=lambda: True, sleep=lambda seconds: None))
    return MainWindow(**folders, steam_closed=lambda change: (closed.append(1), change())[0] and False,
                      steam_running=lambda: False, **kwargs)


def test_vita3k_is_set_up_once_installed(qapp, folders):
    """Once Vita3K is installed, and while it does not run, the app turns its welcome window and its update check
    off in config.yml (owner, 03-11-2026); the Log tab says so once, and nothing is written while Vita3K runs."""
    path = folders["vita3k_config"] / "config.yml"
    before = path.read_text()
    window = _window(folders)
    assert path.read_text() == before                                                 # not installed: left alone
    window.close()
    _install(folders["home"])
    running = [True]
    window = _window(folders, vita3k_running=lambda: running[0])
    assert path.read_text() == before                                                 # Vita3K runs: left alone
    running[0] = False
    window.refresh()
    assert "show-welcome: false\n" in path.read_text() and "check-for-updates-mode: 0\n" in path.read_text()
    assert window.output.toPlainText().splitlines()[-1].endswith(" INFO Vita3K set up: its welcome window off, its update "
                                                            "check off.")
    lines = len(window.output.toPlainText().splitlines())
    window.refresh()
    assert len(window.output.toPlainText().splitlines()) == lines                      # said once
    assert window.vita_fs == folders["vita3k_config"].parent / "storage"               # pref-path still read
    window.close()


def test_no_user_name_on_the_screen(qapp, folders, tmp_path, monkeypatch):
    """The user's folders show as ~ (owner, 03-11-2026: the privacy rule): the game folder and Vita3K's storage on
    the game folder's step, the firmware folder behind its info symbol, and a message with a path in it."""
    monkeypatch.setenv("HOME", str(tmp_path))
    window = _window(folders)
    assert window.folders_state.text() == "<b>~/Games/Vita</b>"                # what goes there: the info symbol
    assert window.folders_info.text_ == ("Drop your games in ~/Games/Vita, .vpk, .zip, .pkg, zRIF license key, or "
                                         "drop a game folder there.")
    assert window.folders_state.toolTip() == "~/Games/Vita\n1 game(s) installed in Vita3K's storage, ~/storage."
    assert window.firmware_info.text_.startswith("Drop your own firmware and font package in ~/Games/Vita/Firmware. ")
    assert str(tmp_path) not in window.firmware_info.text_ + window.firmware_state.toolTip()
    window._job_done((False, f"Vita3K could not be installed: {tmp_path}/emulator is read-only"))
    assert window.running.text() == "Vita3K could not be installed: ~/emulator is read-only"
    window.close()


def test_before_installing(qapp, folders, tmp_path):
    window = _window(folders)
    assert window.pill.text() == "Not installed" and window.vita_fs == tmp_path / "storage"   # pref-path
    # The state alone, in the words every manager uses (owner, 07-11-2026); what Install does in the tip.
    assert window.emulator_state.text() == "Not installed. Install it with the Install button."
    assert f"Install downloads Vita3K build {emulator.VERSION}" in window.emulator_state.toolTip()
    # The state of the firmware and of each part; where they come from: the info symbol (owner, 12-11-2026)
    assert window.firmware_state.text() == "Not installed."                    # the state alone (owner, 18-11-2026)
    assert window.firmware_state.toolTip().splitlines()[:3] == ["System software: not installed",
                                                                "Font package: not installed",
                                                                "Preinstalled apps: not installed"]
    assert window.install_pill.isEnabled() and not window.remove_pill.isEnabled()
    assert not window.game_pill.isEnabled() and not hasattr(window, "firmware_button")
    assert not window.vita3k_button.isEnabled()
    assert [window.table.item(r, 1).text() for r in range(window.table.rowCount())] == ["Two"]
    window.close()


def test_installed_with_firmware_and_games(qapp, folders, tmp_path):
    _install(folders["home"])
    window = _window(folders)
    assert window.pill.text() == "No firmware" and not hasattr(window, "firmware_box")
    assert window.game_pill.isEnabled()
    text = window.firmware_info.text_
    assert "playstation.com/en-us/support/hardware/psvita/system-software" in text and "its official page" in text
    assert "sd_8b5f60b56c3da8365b973dba570c53a5/PSP2UPDAT.PUP" in text and "http" not in window.firmware_state.text()
    install_firmware(tmp_path / "storage", fonts=False)
    window.refresh()
    assert window.pill.text() == "No firmware" and window.firmware_state.text() == "Partly installed."
    install_firmware(tmp_path / "storage")
    window.refresh()
    assert window.pill.text() == "Ready" and window.firmware_state.text() == "Installed."
    assert window.firmware_state.toolTip().splitlines()[:3] == ["System software: installed", "Font package: installed",
                                                                "Preinstalled apps: not installed"]
    assert window.emulator_box.value.text() == emulator.VERSION
    assert window.table.rowCount() == 1 and window.steam_box.value.text() == "0"
    assert window.emulator_state.text() == "Installed. Uninstall with the Uninstall button."
    assert window.emulator_state.toolTip() == (f"Vita3K build {emulator.VERSION} ({emulator.SEMVER}), the build this "
                                               "version of the app was tried with")
    assert not window.install_pill.isEnabled() and window.remove_pill.isEnabled()
    assert not hasattr(window, "play_button")                   # a game is started from Steam (owner, 07-11-2026)
    assert not window.remove_game_pill.isEnabled()                            # nothing chosen yet
    window.table.selectRow(0)
    assert window.remove_game_pill.isEnabled() and window.chosen().title == "Two"
    assert not window.steam_button.isEnabled()                                  # nothing to change
    window.close()


def test_no_games_yet(qapp, folders, tmp_path):
    _install(folders["home"])
    install_firmware(tmp_path / "storage")
    window = _window({**folders, "vita3k_config": write_vita3k_files(tmp_path / "other", str(tmp_path / "empty"))})
    assert window.pill.text() == "No firmware"                                  # another storage: nothing there
    install_firmware(tmp_path / "empty")
    window.refresh()
    assert window.pill.text() == "No games" and "0 game(s) installed" in window.folders_state.toolTip()
    window.close()


def test_the_appimage_updated_itself(qapp, folders):
    _install(folders["home"])
    emulator.appimage(folders["home"]).write_bytes(b"another build")
    window = _window(folders)
    assert window.emulator_state.text() == "Installed. Uninstall with the Uninstall button."
    assert "updated itself" in window.emulator_state.toolTip() and window.emulator_box.value.text() == "other"
    assert window.install_pill.isEnabled()                                      # puts the pinned build back
    window.close()


def test_install_runs_off_the_window(qapp, folders, monkeypatch):
    payload = b"#!/bin/sh\n"
    monkeypatch.setattr(emulator, "SHA256", hashlib.sha256(payload).hexdigest())
    monkeypatch.setattr(emulator, "SIZE", len(payload))
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    window = _window(folders, fetch=lambda url, dest, progress=None: dest.write_bytes(payload))
    window.on_install()
    assert not window.install_pill.isEnabled()                                  # busy
    _wait(window, qapp)
    assert window.running.text() == f"Vita3K build {emulator.VERSION} is installed."
    assert window.version == emulator.VERSION and window.pill.text() == "No firmware"
    window.close()


def test_an_unexpected_error_frees_the_window(qapp, folders, monkeypatch):
    """A job that raises what it does not catch: the window says so and is free again; the app's log has it."""
    def broken(*args, **kwargs):
        raise RuntimeError("no network")
    monkeypatch.setattr(emulator, "install", broken)
    monkeypatch.setattr(sys, "excepthook", lambda *exc: None)      # the app's log takes it: not in a test
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    window = _window(folders)
    window.on_install()
    _wait(window, qapp)
    assert window.running.text() == "It stopped on an error: no network. The View logs tab has the details."
    assert style.BAD in window.running.styleSheet()
    assert window.install_pill.isEnabled() and not window.worker.running
    window.close()


def test_the_firmware_is_taken_from_the_apps_folder(qapp, folders, tmp_path, monkeypatch):
    """The PUP files put in Games/Vita/Firmware are given to Vita3K by themselves, the largest first, one after the
    other, once Vita3K is installed (owner, 03-11-2026): each file once as it is, not while Vita3K runs."""
    monkeypatch.setenv("HOME", str(tmp_path))
    _install(folders["home"])
    log = tmp_path / "args"
    storage = tmp_path / "storage"
    _fake_vita3k(folders["run"], log, f'mkdir -p "{storage}/vs0/vsh" "{storage}/os0" && touch "{storage}/vs0/vsh/x"')
    home = library.firmware_home(tmp_path)
    (home / "fonts").mkdir(parents=True)
    (home / "PSP2UPDAT.PUP").write_bytes(b"\0" * 300)                          # the system software: largest
    (home / "fonts" / "PSP2UPDAT.PUP").write_bytes(b"\0" * 100)
    running = [True]
    window = _window(folders, vita3k_running=lambda: running[0])
    assert not log.exists() and window.settings.get("firmware_given") == []    # Vita3K runs: nothing yet
    running[0] = False
    window.refresh()
    _wait(window, qapp)                                                         # both files, one after the other
    assert log.read_text().splitlines() == [f"--firmware {home / 'PSP2UPDAT.PUP'}",
                                            f"--firmware {home / 'fonts' / 'PSP2UPDAT.PUP'}"]
    assert window.running.text() == "PSP2UPDAT.PUP: the system software installed."
    assert f"{home / 'PSP2UPDAT.PUP'}" not in window.output.toPlainText()       # the home folder as ~
    assert "~/Games/Vita/Firmware/PSP2UPDAT.PUP is given to Vita3K." in window.output.toPlainText()
    assert window.firmware.system and len(window.settings.get("firmware_given")) == 2
    log.unlink()
    window.refresh()
    _wait(window, qapp)
    assert not log.exists()                                                     # given once
    _fake_vita3k(folders["run"], log, f'mkdir -p "{storage}/sa0" && touch "{storage}/sa0/f"')
    (home / "fonts" / "PSP2UPDAT.PUP").write_bytes(b"\0" * 120)                 # replaced: given again
    window.refresh()
    _wait(window, qapp)
    assert log.read_text().strip().endswith("fonts/PSP2UPDAT.PUP") and window.firmware.fonts
    window.close()


def test_the_firmware_installed_through_vita3k(qapp, folders, tmp_path):
    _install(folders["home"])
    log = tmp_path / "args"
    storage = tmp_path / "storage"
    _fake_vita3k(folders["run"], log, f'mkdir -p "{storage}/vs0/vsh" "{storage}/os0" && touch "{storage}/vs0/vsh/x"')
    window = _window(folders)
    pup = tmp_path / "PSP2UPDAT.PUP"
    window.install_firmware(pup)
    _wait(window, qapp)
    assert log.read_text().strip() == f"--firmware {pup}"
    assert window.running.text() == "PSP2UPDAT.PUP: the system software installed."
    assert window.firmware.system and not window.firmware.fonts
    _fake_vita3k(folders["run"], log, f'touch "{storage}/vs0/vsh/x"')                    # the same file again
    window.install_firmware(pup)
    _wait(window, qapp)
    assert window.running.text() == "PSP2UPDAT.PUP: the system software installed."
    os.utime(storage / "vs0" / "vsh" / "x", (1000, 1000))                                 # installed long ago
    _fake_vita3k(folders["run"], log, f'mkdir -p "{storage}/sa0" "{storage}/pd0" && touch "{storage}/sa0/f" '
                                      f'"{storage}/pd0/p"')                              # Sony's two other files
    window.install_firmware(pup)
    _wait(window, qapp)
    assert window.running.text() == "PSP2UPDAT.PUP: the font package and the preinstalled apps installed."
    assert window.firmware.ready and window.firmware.preinstalled
    for part in ("sa0/f", "pd0/p"):
        os.utime(storage / part, (1000, 1000))
    _fake_vita3k(folders["run"], log, 'echo "Firmware Version file not found!"')         # a file Vita3K cannot use
    window.install_firmware(pup)
    _wait(window, qapp)
    assert window.running.text().startswith("Vita3K did not install PSP2UPDAT.PUP: nothing of the firmware was ")
    _fake_vita3k(folders["run"], log, 'echo "Firmware file not found" >&2; exit 1')
    window.install_firmware(pup)
    _wait(window, qapp)
    assert window.running.text() == "Vita3K did not install PSP2UPDAT.PUP: Firmware file not found"
    assert f"color:{style.BAD}" in window.running.styleSheet()
    window.close()


def test_a_package_installed_through_vita3k(qapp, folders, tmp_path):
    _install(folders["home"])
    log = tmp_path / "args"
    game = tmp_path / "storage" / "ux0" / "app" / "PCSB00245"
    _fake_vita3k(folders["run"], log, f'mkdir -p "{game}"')
    window = _window(folders)
    pkg = tmp_path / "Persona 4 Golden.pkg"
    window.install_package(pkg, "KO5ifR1dQ+eHBlOi")
    _wait(window, qapp)
    assert log.read_text().strip() == f"--pkg {pkg} --zrif KO5ifR1dQ+eHBlOi"
    assert window.running.text() == "Persona 4 Golden.pkg is installed: PCSB00245."
    _fake_vita3k(folders["run"], log)
    window.install_package(tmp_path / "update.pkg", "KO5i")
    _wait(window, qapp)
    assert "no new game came with it (an update goes to ux0/patch" in window.running.text()
    window.close()


def test_a_vpk_installed_in_vita3ks_window(qapp, folders, tmp_path):
    _install(folders["home"])
    log = tmp_path / "args"
    _fake_vita3k(folders["run"], log)
    window = _window(folders)
    vpk = tmp_path / "game.vpk"
    window.install_game(vpk)
    deadline = time.monotonic() + 10
    while not log.exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert log.read_text().strip() == str(vpk)
    assert window.install_watch.isActive() and "starts it in its own window" in window.running.text()
    window._watch_install()
    assert window.install_watch.isActive()                                      # not there yet
    make_game(tmp_path / "storage", "Three", "PCSB00003")
    window._watch_install()
    assert not window.install_watch.isActive() and window.running.text() == "Installed in Vita3K: PCSB00003."
    assert window.table.rowCount() == 2
    window.close()


def test_vita3ks_window(qapp, folders, tmp_path):
    """Vita3K settings opens Vita3K's own window, through the run wrapper and without a game."""
    _install(folders["home"])
    log = tmp_path / "args"
    _fake_vita3k(folders["run"], log)
    window = _window(folders)
    window.vita3k_button.click()
    deadline = time.monotonic() + 10
    while not log.exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert log.read_text().splitlines() == [""]
    assert window.output.toPlainText().splitlines()[-1].endswith(" INFO Vita3K's own window was opened.")
    window.close()


def test_the_steam_link(qapp, folders):
    """The info symbol under the games (owner, 18-11-2026, in place of the line of text): a click shows what the
    boxes and Start game do, and Steam in it is a link the app opens itself."""
    import re
    opened = []
    window = _window(folders, open_url=lambda url: opened.append(url) or True)
    assert not hasattr(window, "steam_hint")
    window.show()
    window.steam_info.click()
    label = window.steam_info.popup.findChild(QLabel)
    assert re.sub(r"<[^>]+>", "", label.text()) == ("A checkmark before a game adds the game to Steam. Screen setting sets "
                                                    "how it fills the screen. When you click Start in Steam, the game "
                                                    "starts from Steam. Start game starts it directly, without Steam.")
    assert ">Steam</a>" in label.text() and not label.openExternalLinks()
    label.linkActivated.emit("steam://open/games")
    assert opened == ["steam://open/games"] and "Steam was opened." in window.output.toPlainText()
    window.close()


def test_steam_added_and_taken_out(qapp, folders, monkeypatch):
    _install(folders["home"])
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    closed = []
    window = _window(folders, closed=closed)
    window.table.item(0, 0).setCheckState(Qt.CheckState.Checked)
    assert window.steam_button.isEnabled()
    add, remove = window.steam_plan()
    assert [g.title for g in add] == ["Two"] and remove == []
    window.on_update_steam()
    _wait(window, qapp)
    assert closed == [1] and window.running.text().startswith("1 game(s) in Steam")
    assert shortcuts.in_steam(folders["steam_dir"]) == {"PCSE00002": "[PS Vita] Two"}
    assert window.steam_box.value.text() == "1" and window.table.item(0, 0).checkState() == Qt.CheckState.Checked
    window.table.item(0, 0).setCheckState(Qt.CheckState.Unchecked)
    add, remove = window.steam_plan()
    assert add == [] and [g.title for g in remove] == ["Two"]
    window.on_update_steam()
    _wait(window, qapp)
    assert shortcuts.in_steam(folders["steam_dir"]) == {} and "1 taken out" in window.running.text()
    window.close()


def test_a_shortcut_of_a_game_no_longer_installed_is_taken_out(qapp, folders):
    _install(folders["home"])
    gone = Game(Path("/old/ux0/app/PCSB00099"), "Gone", "PCSB00099")
    steam.write_shortcuts(folders["steam_dir"], shortcuts.changes([gone], [], folders["run"], Path("/i.png"), {},
                                                                  art=False))
    window = _window(folders)
    add, remove = window.steam_plan()
    assert add == [] and [(g.name, g.title) for g in remove] == [("PCSB00099", "[PS Vita] Gone")]
    assert window.steam_button.isEnabled()
    window.close()


def test_no_steam_game_mode_or_no_wrapper(qapp, folders, monkeypatch):
    _install(folders["home"])
    monkeypatch.setattr(steam, "find_steam", lambda: None)                       # None: looked up, and not found
    window = _window({**folders, "steam_dir": None})
    window.table.item(0, 0).setCheckState(Qt.CheckState.Checked)
    assert not window.steam_button.isEnabled() and "never started" in window.steam_button.toolTip()
    window.close()
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "gamescope")
    window = _window(folders)
    window.table.item(0, 0).setCheckState(Qt.CheckState.Checked)
    assert not window.steam_button.isEnabled() and "Desktop Mode" in window.steam_button.toolTip()
    window.close()
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    folders["run"].unlink()
    window = _window(folders)
    window.table.item(0, 0).setCheckState(Qt.CheckState.Checked)
    window.on_update_steam()
    assert "install PS5 Vita3K Manager through the portal first" in window.running.text()
    assert not window.worker.running
    window.close()


def test_the_blue_look(qapp, folders, monkeypatch):
    """PS5 RPCS3 Manager's design (owner, 07-11-2026): the Refresh pill and the boxes in the header, the action pills
    under the header's, the tabs; Games Install opens the menu of what to install from."""
    from PyQt6.QtWidgets import QMenu
    _install(folders["home"])
    window = _window(folders)
    OUTLINE = style.OUTLINE                             # silver, the managers' black design
    assert style.BLUE in window.styleSheet()
    assert window.covers_button.property("primary") is None and window.steam_button.property("primary")
    assert window.vita3k_button.property("primary") is None
    assert style.BLUE in window.emulator_box.styleSheet() and style.BLUE in window.refresh_pill.styleSheet()
    assert [(p.value.text(), p.caption.text()) for p in window.actions] == [
        ("Games", "Install"), ("Games", "Uninstall")]
    assert [(p.value.text(), p.caption.text()) for p in window.header_pills[1:3]] == [
        ("Vita3K", "Install"), ("Vita3K", "Uninstall")]
    for pill in (*window.header_pills, *window.actions):
        sheet = pill.styleSheet()                       # the blue left edge only, also under the mouse (owner)
        assert sheet.rfind(f"border-left-color:{style.BLUE}") > sheet.rfind(OUTLINE) >= 0, pill.caption.text()
        assert style.HOVER_SHEEN in sheet and style.BLUE_TINT not in sheet
    assert "QTabBar::tab" in window.styleSheet() and "QComboBox" in window.styleSheet()
    assert [window.tabs.tabText(i) for i in range(window.tabs.count())] == ["Your games", "Start game",
                                                                            "Start in Steam", "Memory cards",
                                                                            "View logs", "Clear logs"]
    shown = []
    monkeypatch.setattr(QMenu, "popup", lambda menu, point, *a: shown.append(menu))
    window.game_pill.click()
    assert shown == [window.game_menu]
    assert [a.text() for a in window.game_menu.actions()] == ["From a file (.vpk, .zip, .pkg)…",
                                                              "From a dumped folder…"]
    window.close()


def test_a_newer_vita3k_is_mentioned(qapp, folders):
    from bazzite_console_core.updates import ReleaseInfo
    _install(folders["home"])
    release = ReleaseInfo("4200", "4200", "https://github.com/Vita3K/Vita3K-builds/releases/tag/4200", "2026-11-30")
    window = _window(folders, newer_release=lambda: release)
    deadline = time.monotonic() + 10
    while window.newer is None and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    tip = window.emulator_state.toolTip()                   # the line stays the state; the tip and the log say
    assert window.emulator_state.text() == "Installed. Uninstall with the Uninstall button."
    assert "Vita3K build 4200 is out (2026-11-30)" in tip and "releases/tag/4200" in tip
    assert "Vita3K build 4200 is out (2026-11-30)" in window.output.toPlainText()
    assert window.install_pill.isEnabled() is False                                # it never installs that one
    window.close()


def test_the_log_tab(qapp, folders):
    """What the window says goes to the Log tab with the time, after what the log file held already."""
    folders["log_path"].write_text("07-11-2026 22:14:00 INFO PS5 Vita3K Manager 2.2.0 started\n")
    window = _window(folders)
    assert window.output.toPlainText().splitlines() == ["07-11-2026 22:14:00 INFO PS5 Vita3K Manager 2.2.0 started"]
    window.say("Steam was not changed: no Steam", ok=False)
    lines = window.output.toPlainText().splitlines()
    assert lines[-1][:19].count("-") == 2 and lines[-1][10] == " "               # DD-MM-YYYY HH:MM:SS
    assert lines[-1].endswith(" ERROR Steam was not changed: no Steam") and style.BAD in window.running.styleSheet()
    assert str(folders["log_path"]) in window.tabs.widget(4).findChildren(QLabel)[0].text()
    window.close()


def test_clear_logs_empties_the_log(qapp, folders):
    """Clear logs, the tab beside Log that is a button (owner, 18-11-2026): the log file emptied, the older ones
    beside it removed and the Log tab emptied with them, the open page kept."""
    log = folders["log_path"]
    log.write_text("18-11-2026 10:00:00 INFO PS5 Vita3K Manager started\n")
    older = log.with_name(log.name + ".1")
    older.write_text("17-11-2026 10:00:00 INFO older\n")
    window = _window(folders)
    tabs, clear = window.tabs, window.clear_tab.index
    assert tabs.tabText(clear) == "Clear logs" and tabs.tabText(clear - 1) == "View logs"
    assert clear == tabs.count() - 1 and "Manager started" in window.output.toPlainText()
    tabs.setCurrentIndex(clear - 1)
    tabs.tabBarClicked.emit(clear)
    tabs.setCurrentIndex(clear)
    assert tabs.currentIndex() == clear - 1                                     # the Log tab stays open
    assert log.read_text() == "" and not older.exists() and window.output.toPlainText() == ""
    assert window.running.text() == "The log was cleared."
    window.close()


def test_the_blueprint_layout(qapp, folders):
    """The managers' design (owner, 18-11-2026, PS5 PPSSPP Manager's): the window 900 wide when it opens, which is also
    its narrowest, and what is in it asks for no more; Play time the last pill of the second row; the six tabs
    share the whole width, the last one up to the margin, with no line over them; under the header's pills the two
    links alone, in the type of a pill's caption, each still a link."""
    import re
    window = _window(folders)
    window.show()
    qapp.processEvents()
    bar = window.tabs.tabBar()
    assert window.width() == 900 == window.minimumWidth()
    assert window.centralWidget().minimumSizeHint().width() <= 900 and window.height() == 606
    assert [b.caption.text() for b in window.header_pills] == ["Vita3K version", "Install", "Uninstall",
                                                               "Click to refresh"]      # no Firmware box
    assert window.tabs.tabText(3) == "Memory cards" and window.tabs.widget(3) is window.saves_page
    assert window.time_box.caption.text() == "Play time" and window.time_box.y() == window.game_pill.y()
    assert window.time_box.x() > window.game_pill.x() and abs(window.time_box.width()
                                                                     - window.second_row[0].width()) <= 1
    assert bar.count() == 6 and len({bar.tabRect(i).width() for i in range(6)}) <= 2    # equal but for a pixel
    assert not bar.drawBase()
    assert bar.tabRect(0).left() <= 1 and abs(bar.tabRect(5).right() - (window.tabs.width() - 1)) <= 1
    # The version and the two links behind the info symbol, in silver (owner, 04-12-2026)
    lines = re.sub(r"<(?!br>)[^>]+>", "", window.about.text_).split("<br>")
    assert lines == [APP_NAME, f"Version {__version__}", "Vita3K's release notes · Wiki"]
    assert f"href='{emulator.RELEASE_PAGE}'" in window.about.text_ and style.SILVER in window.about.text_
    assert window.about.width() == 28 and window.about.border() == style.SILVER
    assert [label.text() for label in window.record_keys] == [
        "Recording:", "F8 = 30 fps. F9 = 60 fps. F10 = Stop.", "Screenshot:", "F11."]       # under Installed version
    assert all(label.isVisible() for label in window.record_keys)                   # a KDE desktop (conftest)
    window.close()


def test_the_play_time_in_the_second_row(qapp, folders, tmp_path):
    """Play time, the last pill of the second row (owner, 18-11-2026): all games together, as Vita3K counts it in
    its time.xml, each game's time in the tip under its title."""
    window = _window(folders)
    assert window.time_box.value.text() == "—" and "none yet" in window.time_box.toolTip()
    (window.vita_fs / "ux0" / "user").mkdir(parents=True, exist_ok=True)
    name = window.games[0].name
    (window.vita_fs / "ux0" / "user" / "time.xml").write_text(
        f'<time><user id="00"><app last-time-used="1795000000" time-used="5400">{name}</app>'
        '<app last-time-used="0" time-used="65">PCSX99999</app></user></time>')
    window.refresh()
    assert window.time_box.value.text() == "1 h 31 min"
    tip = window.time_box.toolTip().splitlines()
    assert tip[1].startswith(f"{window.games[0].title}: 1 h 30 min, last played ") and tip[2] == "PCSX99999: 1 min 5 s"
    window.close()



def test_covers_with_the_suites_key(qapp, folders, monkeypatch, tmp_path):
    """Steam artwork… keeps the suite's key; Update Steam then looks up the games and puts the cover on the portrait,
    and a game in Steam not looked up yet makes the button do something again."""
    from PyQt6.QtGui import QColor, QImage
    from PyQt6.QtWidgets import QInputDialog

    picture = QImage(600, 900, QImage.Format.Format_ARGB32)
    picture.fill(QColor("#0000ff"))
    picture.save(str(tmp_path / "blue.png"))
    asked = []

    def get(url: str, headers: dict[str, str]) -> bytes:
        asked.append(url)
        if "search/" in url:
            return json.dumps({"success": True, "data": [{"id": 1, "name": "Two"}]}).encode()
        if "grids/" in url:
            return json.dumps({"success": True, "data": [{"score": 1, "mime": "image/png",
                                                          "url": "https://cdn2.steamgriddb.com/p.png"}]}).encode()
        return (tmp_path / "blue.png").read_bytes()
    _install(folders["home"])
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    key = tmp_path / "key"
    window = _window(folders, covers_home=tmp_path / "covers", covers_get=get, covers_key=key)
    window.table.item(0, 0).setCheckState(Qt.CheckState.Checked)
    window.on_update_steam()
    _wait(window, qapp)
    assert asked == [] and not window.steam_button.isEnabled()                  # no key: nothing asked
    monkeypatch.setattr(QInputDialog, "exec", lambda self: (self.setTextValue("0123456789abcdef"), 1)[1])
    window.on_covers()
    assert key.read_text() == "0123456789abcdef\n"
    assert window.no_cover == {"PCSE00002"} and window.steam_button.isEnabled()
    window.on_update_steam()
    _wait(window, qapp)
    assert window.running.text().startswith("Covers: SteamGridDB had pictures for 1 of 1 game(s).\n1 game(s) in")
    assert not any("heroes/" in url or "logos/" in url for url in asked)        # the portrait alone
    assert "0123456789abcdef" not in window.output.toPlainText()
    number = shortcuts.entry(window.games[0], "[PS Vita] Two", folders["run"], LOGO_PATH)["appid"] & 0xFFFFFFFF
    grid = steam.user_folders(folders["steam_dir"])[0] / "grid"
    assert QImage(str(grid / f"{number}p.png")).pixelColor(300, 450).name() == "#0000ff"
    assert window.no_cover == set() and not window.steam_button.isEnabled()
    window.close()


def test_remove_game_asks_what_to_keep(qapp, folders, monkeypatch, tmp_path):
    """Games Uninstall (Remove game… until 20-11-2026; owner, 03-11-2026): the keep window lists what would go; Cancel deletes nothing, Delete marked
    deletes the rows still ticked off the window's thread and says what went and what stayed."""
    from PyQt6.QtWidgets import QDialog
    from bazzite_console_core.keep_dialog import KeepDialog
    _install(folders["home"])
    window = _window(folders)
    assert not window.remove_game_pill.isEnabled()                            # nothing chosen yet
    window.table.selectRow(0)
    game = window.chosen()
    assert game.title == "Two" and window.remove_game_pill.isEnabled()
    target = tmp_path / "storage" / "ux0" / "app" / "PCSE00002"
    assert target.exists()
    seen = []
    monkeypatch.setattr(KeepDialog, "exec", lambda self: (seen.append(self.items), QDialog.DialogCode.Rejected)[1])
    window.on_remove_game()
    assert [item.label for item in seen[0]] == ["The game, ux0/app/PCSE00002"] and target.exists()
    assert window.running.text() == "Nothing was deleted."

    def keep_it(self):
        self.items[0].delete = False
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(KeepDialog, "exec", keep_it)
    window.on_remove_game()
    _wait(window, qapp)
    assert target.exists() and window.running.text() == "Two: deleted nothing. Kept: The game, ux0/app/PCSE00002."
    window.table.selectRow(0)
    monkeypatch.setattr(KeepDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    window.on_remove_game()
    _wait(window, qapp)
    assert not target.exists() and window.running.text() == "Two: deleted The game, ux0/app/PCSE00002."
    assert "Two" not in [window.table.item(r, 1).text() for r in range(window.table.rowCount())]
    window.close()


def test_the_screen_setting(qapp, folders):
    """The Screen setting column (owner, 29-11-2026): the game's own file in Vita3K, config.yml's choice without one,
    the emulator part written alone with config.yml's values beside it, a file's other parts kept, and nothing while
    Vita3K runs."""
    from xml.etree import ElementTree
    from vita3k_manager import userdata
    config = folders["vita3k_config"]
    path = config / "config" / "config_PCSE00002.xml"
    running = [False]
    window = _window(folders, vita3k_running=lambda: running[0])
    assert window.table.horizontalHeaderItem(5).text() == "Screen setting"
    box = window.table.cellWidget(0, 5)
    assert [box.itemText(i) for i in range(box.count())] == ["As the PS Vita", "Fill screen"]
    assert box.currentData() == userdata.FIT and not path.exists()
    box.setCurrentIndex(box.findData(userdata.FILL))
    root = ElementTree.parse(path).getroot()
    assert root.tag == "config" and [child.tag for child in root] == ["emulator"]
    assert root.find("emulator").attrib == {"file-loading-delay": "0", "stretch-the-display-area": "true",
                                            "fullscreen-hd-res-pixel-perfect": "false"}
    assert path.read_text().startswith("<?xml") and window.running.text() == "Two: Fill screen."
    gpu = ElementTree.SubElement(root, "gpu", {"v-sync": "false"})
    ElementTree.ElementTree(root).write(path)
    window.refresh()
    box = window.table.cellWidget(0, 5)
    assert box.currentData() == userdata.FILL
    box.setCurrentIndex(box.findData(userdata.FIT))
    root = ElementTree.parse(path).getroot()
    assert root.find("gpu").attrib == gpu.attrib and root.find("emulator").get("stretch-the-display-area") == "false"
    running[0] = True
    window.table.cellWidget(0, 5).setCurrentIndex(1)
    assert "stretch-the-display-area=\"false\"" in path.read_text()
    assert window.running.text() == "Vita3K is running: close it first, then change the screen setting."
    assert window.table.cellWidget(0, 5).currentData() == userdata.FIT
    window.close()


def test_without_its_own_file_a_game_shows_config_yml_s_choice(qapp, folders):
    from vita3k_manager import userdata
    config = folders["vita3k_config"] / "config.yml"
    config.write_text(config.read_text().replace("stretch_the_display_area: false", "stretch_the_display_area: true"))
    window = _window(folders)
    assert window.table.cellWidget(0, 5).currentData() == userdata.FILL
    window.close()


def test_start_game_starts_the_chosen_game_directly(qapp, folders):
    """The Start game tab (owner, 29-11-2026, as BC-250 KytyPS5 Manager's): the chosen game started without Steam,
    with its Steam shortcut's launch line, and the open tab stays open. Without a chosen game, without Vita3K or
    while Vita3K runs, it says what to do first and starts nothing."""
    started, running = [], [False]
    window = _window(folders, game_start=started.append, vita3k_running=lambda: running[0])
    tabs, start = window.tabs, window.start_tab.index
    assert start == 1 and tabs.tabText(start) == "Start game" and "without Steam" in tabs.tabToolTip(start)
    window.table.clearSelection()
    tabs.tabBarClicked.emit(start)
    assert started == [] and window.running.text().startswith("Choose a game under Your games first")
    window.table.selectRow(0)
    tabs.tabBarClicked.emit(start)
    assert started == [] and window.running.text() == "Install Vita3K first: Start game starts the game in it."
    _install(folders["home"])
    window.refresh()
    window.table.selectRow(0)
    running[0] = True
    window.on_start_game()
    assert started == [] and window.running.text() == "Vita3K is running: close it first, then start the game."
    window.vita3k_running = lambda: bool(started)
    tabs.setCurrentIndex(3)
    tabs.tabBarClicked.emit(start)
    tabs.setCurrentIndex(start)
    _wait(window, qapp)
    assert started == [[str(folders["run"]), "--frontend", "sdl", "-r", "PCSE00002"]]
    assert window.running.text() == "Two runs, started directly." and tabs.currentIndex() == 3
    window.close()


def test_start_in_steam_starts_the_chosen_game_through_steam(qapp, folders, monkeypatch):
    """The Start in Steam tab (Start game until 29-11-2026; owner, 12-11-2026), a tab that is a button: a click starts the game chosen under Your
    games through Steam, by its shortcut's number, and the open tab stays open. Without a chosen game, or with one
    that is not in Steam yet, it says what to do first and starts nothing."""
    _install(folders["home"])
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    opened = []
    window = _window(folders, open_url=lambda url: opened.append(url) or True)
    tabs, start = window.tabs, window.steam_tab.index
    assert start == 2 and tabs.tabText(start) == "Start in Steam" and "Steam" in tabs.tabToolTip(start)
    window.table.clearSelection()
    tabs.tabBarClicked.emit(start)                                           # no game chosen
    assert opened == [] and window.running.text().startswith("Choose a game under Your games first")
    window.table.selectRow(0)
    title = window.chosen().title
    tabs.tabBarClicked.emit(start)                                           # chosen, but not in Steam yet
    assert opened == [] and window.running.text() == (f"{title} is not in Steam yet: check it and press Update Steam "
                                                      "first.")
    window.table.item(0, 0).setCheckState(Qt.CheckState.Checked)
    window.on_update_steam()
    _wait(window, qapp)
    window.table.selectRow(0)
    (name,) = shortcuts.in_steam(folders["steam_dir"]).values()
    tabs.setCurrentIndex(3)
    tabs.tabBarClicked.emit(start)                                           # a click on the tab
    tabs.setCurrentIndex(start)                                              # as the click goes on to select it
    assert window.running.text().startswith(f"Starting {title} through Steam")      # off the window's thread
    _wait(window, qapp)
    assert opened == [steam.play_url(steam.appid(f'"{folders["run"]}"', name))]
    assert opened[0].startswith("steam://rungameid/")
    assert window.running.text() == f"{title} runs, started through Steam."
    assert tabs.currentIndex() == 3                                          # Memory cards is still open
    window.table.selectRow(0)
    window.open_url = lambda url: False
    window.on_start_in_steam()
    _wait(window, qapp)
    assert window.running.text() == f"{title} was not started: xdg-open is missing."
    window.close()


def test_the_controller_state_beside_the_title(qapp, folders, tmp_path):
    """Controller connected or No controller (owner, 18-11-2026: as the other managers show it), from the kernel's
    list of input devices, looked at again every few seconds; Steam's own virtual controller does not count."""
    devices = tmp_path / "devices"
    window = _window(folders, devices=devices)
    assert window.controller.text() == "No controller" and window.controller.kind == "warn"
    assert window.controller_timer.isActive() and window.controller_timer.interval() == window.CONTROLLER_POLL
    devices.write_text('I: Bus=0003 Vendor=28de Product=11ff Version=0001\nN: Name="Steam Virtual Gamepad"\n'
                       'H: Handlers=event9 js0\n\n'
                       'I: Bus=0005 Vendor=054c Product=0ce6 Version=8100\nN: Name="DualSense Wireless Controller"\n'
                       'H: Handlers=event10 js1\n\n'
                       'I: Bus=0005 Vendor=054c Product=0ce6 Version=8100\n'
                       'N: Name="DualSense Wireless Controller Motion Sensors"\nH: Handlers=event11 js2\n')
    window.show_controller()
    assert window.controller.text() == "Controller connected" and window.controller.kind == "ok"
    assert "DualSense Wireless Controller." in window.controller.toolTip()
    window.show()
    qapp.processEvents()
    assert window.pill.x() < window.controller.x()                              # after the app's own state
    window.close()
    assert not window.controller_timer.isActive()


def test_the_version_pill(qapp, folders, monkeypatch):
    """The version is a pill (owner, 20-11-2026, as shadPS4's own launcher): its menu lists the builds installed and
    puts another in use; Manage versions… opens the version manager (core's BuildsDialog) on the same folder."""
    from bazzite_console_core import builds_dialog
    home = folders["home"]
    for folder in (emulator.VERSION, "other"):
        (home / folder).mkdir(parents=True, exist_ok=True)
        (home / folder / emulator.MEMBER).write_text("")
    (home / "current").symlink_to(emulator.VERSION)
    window = _window(folders)
    assert window.emulator_box.isEnabled()
    window.on_versions_menu()
    actions = [a for a in window.versions_menu.actions() if not a.isSeparator()]
    labels = [a.text() for a in actions]
    assert sorted(labels[:-1]) == sorted([f"{emulator.VERSION} (tested)", "other"]) and labels[-1] == "Manage versions…"
    assert next(a for a in actions if a.text().endswith("(tested)")).isChecked()
    window.versions_menu.hide()
    next(a for a in actions if a.text() == "other").trigger()
    assert window.version == "other" and window.running.text().endswith("is in use. It was not tried on the board.")
    assert window.install_pill.isEnabled()                                      # puts the tested build back
    opened = []
    monkeypatch.setattr(builds_dialog.BuildsDialog, "exec",
                        lambda dialog: opened.append((dialog.home, dialog.tested.version, dialog.member)) or 0)
    actions[-1].trigger()
    assert opened == [(home, emulator.VERSION, emulator.MEMBER)]
    window.close()


def test_start_in_steam_waits_for_a_steam_that_does_not_run(qapp, folders, monkeypatch):
    """Start in Steam with Steam closed (owner, 20-11-2026, first in PS5 shadPS4 Manager: Steam came up and the game never
    started, while the line said it did): Steam is started and waited for before the game's address is given, and
    what went wrong is said. While Vita3K runs, no second one is started."""
    _install(folders["home"])
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    opened, ran, ready = [], [], iter([False, False, True])
    window = _window(folders, open_url=lambda url: opened.append(url) or True,
                     steam_play=lambda url, open_url, started: steam.play(
                         url, open_url, lambda: bool(opened), run=ran.append, running=lambda: False,
                         ready=lambda: next(ready), sleep=lambda seconds: None))
    window.table.item(0, 0).setCheckState(Qt.CheckState.Checked)
    window.on_update_steam()
    _wait(window, qapp)
    window.table.selectRow(0)
    title = window.chosen().title
    window.on_start_in_steam()
    _wait(window, qapp)
    assert ran == [steam.start_command()] and len(opened) == 1
    assert window.running.text() == f"{title} runs, started through Steam."

    def never(url, open_url, started):
        raise steam.SteamError("Steam did not start within 120 seconds.")
    window.steam_play = never
    window.table.selectRow(0)
    window.on_start_in_steam()
    _wait(window, qapp)
    assert window.running.text() == f"{title} was not started: Steam did not start within 120 seconds."
    window.vita3k_running = lambda: True
    window.table.selectRow(0)
    window.on_start_in_steam()
    assert window.running.text() == "Vita3K is running: close it first, then start the game."
    window.close()


def test_a_game_in_steam_more_than_once_is_said_and_update_steam_leaves_one(qapp, folders, monkeypatch):
    """Owner, 20-11-2026 (first in PS5 shadPS4 Manager: "multiple entries for the same game in Steam ... a check for
    that and a feature to fix it"): the window says which game is there more than once, the box's tooltip too, and
    Update Steam, lit for it, leaves one shortcut."""
    _install(folders["home"])
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    window = _window(folders)
    window.table.item(0, 0).setCheckState(Qt.CheckState.Checked)
    window.on_update_steam()
    _wait(window, qapp)
    assert window.doubles == {} and not window.steam_button.isEnabled()
    (path,) = folders["steam_dir"].glob("userdata/*/config/shortcuts.vdf")
    values = steam.read_vdf(path.read_bytes())
    items = list(values["shortcuts"].values())
    ours = next(item for item in items if shortcuts.ours(item))
    lower = {("exe" if k == "Exe" else "launchoptions" if k == "LaunchOptions" else k): v for k, v in ours.items()}
    path.write_bytes(steam.write_vdf({"shortcuts": {str(n): i for n, i in enumerate([*items, lower])}}))
    window.refresh()
    title = window.games[0].title
    assert list(window.doubles.values()) == [1]
    assert window.running.text() == f"In Steam more than once: {title} (2 times). Update Steam leaves one of each."
    assert window.table.item(0, 0).toolTip() == "In Steam 2 times: Update Steam leaves one"
    assert window.steam_button.isEnabled() and window.steam_box.value.text() == "1"
    asked = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: (asked.append(a[2]),
                                                                  QMessageBox.StandardButton.Yes)[1])
    window.on_update_steam()
    _wait(window, qapp)
    assert "1 double shortcut(s) taken out" in asked[0]
    left = [i for i in steam.read_vdf(path.read_bytes())["shortcuts"].values() if shortcuts.ours(i)]
    assert len(left) == 1 and window.doubles == {} and not window.steam_button.isEnabled()
    assert window.table.item(0, 0).toolTip() == "In Steam"
    window.close()


def test_the_steam_state_follows_the_sign_in(qapp, folders, monkeypatch):
    """Steam in the title row (owner, 22-11-2026), a round symbol since 04-12-2026: blue while Steam runs and is
    signed in, orange otherwise, looked at again with the controller."""
    import vita3k_manager.main_window as module
    signed = [False]
    monkeypatch.setattr(module.steam, "signed_in", lambda folder: signed[0])
    window = _window(folders)
    assert window.steam_state.colour() == style.BAD and window.steam_state.kind == "bad"
    assert window.steam_state.toolTip() == "Steam not signed in\n" + module.STEAM_OFF
    assert window.pill.name == "Vita3K" and window.controller.name == "Controller"
    signed[0] = True
    window.show_steam()
    assert window.steam_state.kind == "ok" and window.steam_state.toolTip() == "Steam signed in\n" + module.STEAM_ON
    window.close()


def test_exit_vita3k_is_on_while_vita3k_runs_and_ends_it_at_once(qapp, folders):
    """Exit Vita3K (owner, 22-11-2026): the first button of the row under Your games, on only while Vita3K runs; a
    click ends it with no question and the line under the tabs says so."""
    runs = [True]
    ended: list[int] = []

    def end() -> list[int]:
        ended.append(1)
        runs[0] = False
        return [10]

    window = _window(folders, vita3k_running=lambda: runs[0], vita3k_end=end)
    row = window.exit_button.parentWidget().layout()
    buttons = next(row.itemAt(i).layout() for i in range(row.count())
                   if row.itemAt(i).layout() is not None and row.itemAt(i).layout().indexOf(window.exit_button) >= 0)
    assert buttons.indexOf(window.exit_button) + 1 == buttons.indexOf(window.vita3k_button)
    assert window.exit_button.text() == "Exit Vita3K"
    assert "without saving" in window.exit_button.toolTip()
    assert window.exit_button.isEnabled()
    window.exit_button.click()
    assert ended == [1]
    assert window.running.text() == "Vita3K was ended."
    assert not window.exit_button.isEnabled()
    window.vita3k_end = lambda: []
    window.on_exit_vita3k()
    assert window.running.text() == "Vita3K was not running."
    window.close()


def test_vita3k_running_and_end_read_proc(tmp_path):
    """Vita3K's process is found by its name, and ending it ends what it started first."""
    proc = tmp_path / "proc"
    for pid, comm, state, parent in ((10, emulator.MEMBER[:15], "S", 1), (20, "child", "S", 10), (30, "bash", "S", 1)):
        (proc / str(pid)).mkdir(parents=True)
        (proc / str(pid) / "comm").write_text(comm + "\n")
        (proc / str(pid) / "stat").write_text(f"{pid} ({comm}) {state} {parent} 0\n")
    assert emulator.running(proc)
    sent: list[int] = []
    assert processes.end(processes.find(emulator.is_vita3k, proc), proc, kill=lambda pid, sig: sent.append(pid))
    assert sent == [20, 10]
    (proc / "10" / "stat").write_text(f"10 ({emulator.MEMBER[:15]}) Z 1 0\n")
    assert not emulator.running(proc)


def test_view_logs_shows_the_emulators_log_too(qapp, folders):
    """View logs (owner, 26-11-2026): two radio buttons above the log choose the app's log or what Vita3K printed
    (emulator.log beside it, which the run wrapper writes). The hint names the file shown. A line the app logs
    shows only while its own log is shown. Clear logs empties the log shown, with its older ones."""
    from vita3k_manager import APP_NAME
    log = folders["log_path"]
    log.write_text("26-11-2026 10:00:00 INFO the app's line\n")
    emulator_log = log.with_name("emulator.log")
    emulator_log.write_text("26-11-2026 10:00:01 INFO Vita3K started: ~/game\nprinted\n")
    older = log.with_name("emulator.log.1")
    older.write_text("old\n")
    window = _window(folders)
    page = window.log_page
    assert page.app_button.text() == APP_NAME and page.emulator_button.text() == "Vita3K"
    assert page.app_button.isChecked() and "the app's line" in window.output.toPlainText()
    assert log.name in page.hint.text() and "emulator.log" not in page.hint.text()
    page.emulator_button.click()
    assert window.output.toPlainText().endswith("printed") and "emulator.log" in page.hint.text()
    window.note("a line of the app's")
    assert "a line of the app's" not in window.output.toPlainText()
    window.tabs.tabBarClicked.emit(window.clear_tab.index)
    assert emulator_log.read_text() == "" and not older.exists() and window.output.toPlainText() == ""
    assert log.read_text().startswith("26-11-2026 10:00:00 INFO the app's line")          # the app's log kept
    page.app_button.click()
    assert "the app's line" in window.output.toPlainText()
    window.close()
    window.close()


def test_a_window_without_a_controller_says_so_on_the_desktop_once(qapp, folders, tmp_path, notifications):
    """Opened without a controller, the window sends one desktop notification (owner, 28-11-2026); a controller
    gone later, or a window opened with one, sends none."""
    devices = tmp_path / "devices"
    devices.write_text('I: Bus=0003 Vendor=054c Product=0ce6 Version=8111\nN: Name="DualSense"\n'
                       "H: Handlers=event3 js0\n")
    window = _window(folders, devices=devices)
    devices.write_text("")
    window.show_controller()
    assert notifications == []
    window.close()
    window = _window(folders, devices=devices)
    window.show_controller()
    assert [args[1] for args in notifications] == ["No controller connected"]
    assert "wake it" in notifications[0][2] and "PS button" not in notifications[0][2]
    window.close()
