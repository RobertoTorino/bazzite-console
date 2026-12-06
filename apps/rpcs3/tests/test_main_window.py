# SPDX-License-Identifier: GPL-3.0-or-later
"""The window on folders made in a temp folder: the states before and after installing, the firmware, the games in
the table, the game folders, the packages, each game's screen, RPCS3's files set up (its GUI settings, player 1),
the plan for Steam, installing through the worker, Steam's shortcuts changed with a fake "close Steam", the
controller state, the play time, the Log tab, the Steam link and the blue look; built as PS5 PCSX2 Manager's window
(owner, 24-10-2026)."""

from __future__ import annotations

import hashlib
import json
import struct
import sys
import time
from pathlib import Path

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QMessageBox

from conftest import make_disc_game, make_hdd_game, write_rpcs3_files

from bazzite_console_core import processes, steam
from rpcs3_manager import APP_NAME, __version__, library, LOGO_PATH, emulator, shortcuts, style, userdata
from rpcs3_manager.games import Game
from rpcs3_manager.main_window import RUNNING, RUNNING_INSTALL, SOUND_MUTED, STEAM_URL, MainWindow, install_message

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def folders(tmp_path):
    rpcs3 = write_rpcs3_files(tmp_path / "rpcs3", firmware=None)
    make_hdd_game(rpcs3 / "dev_hdd0" / "game" / "NPUB00002", "Two", "NPUB00002")
    make_disc_game(tmp_path / "Games" / "PS3" / "one", "One", "BLUS00001")   # the app's own folder
    config = tmp_path / "Steam" / "userdata" / "1000" / "config"
    config.mkdir(parents=True)
    run = tmp_path / "bin" / "ps5-rpcs3-run"
    run.parent.mkdir()
    run.write_text("#!/bin/sh\n")
    log = tmp_path / "data" / "ps5-rpcs3-manager" / "ps5-rpcs3-manager.log"
    log.parent.mkdir(parents=True)
    return {"home": tmp_path / "emulator", "rpcs3_home": rpcs3, "steam_dir": tmp_path / "Steam", "run": run,
            "log_path": log, "user_home": tmp_path, "drives": lambda: []}


@pytest.fixture(autouse=True)
def pinned_size(monkeypatch):
    """The AppImage _install() writes (empty) is the pinned build's size."""
    monkeypatch.setattr(emulator, "SIZE", 0)


def _install(home: Path) -> None:
    (home / emulator.VERSION).mkdir(parents=True)
    (home / emulator.VERSION / emulator.MEMBER).write_text("")
    (home / "current").symlink_to(emulator.VERSION)


def _pup(version: str) -> bytes:
    """A PUP as RPCS3 reads its version: the header (SCEUF, two versions, one file, the header's and data's length),
    one 32-byte entry for file 0x100 and that file's text."""
    text = f"{version}\n".encode()
    header = userdata.PUP_MAGIC + struct.pack(">QQQQQ", 1, 1, 1, 48 + 32, len(text))
    entry = struct.pack(">QQQQ", userdata.PUP_VERSION, 48 + 32, len(text), 0)
    return header + entry + text


def _firmware(rpcs3: Path, text: str = "release:04.9200:\n") -> None:
    version = rpcs3 / "dev_flash" / "vsh" / "etc" / "version.txt"
    version.parent.mkdir(parents=True, exist_ok=True)
    version.write_text(text)


def _wait(window, qapp) -> None:
    deadline = time.monotonic() + 10
    while window.worker.running and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    qapp.processEvents()


def _window(folders, **kwargs) -> MainWindow:
    closed = kwargs.pop("closed", [])
    kwargs.setdefault("newer_release", lambda: None)                         # never GitHub in a test
    kwargs.setdefault("devices", folders["home"].parent / "no-devices")       # no controller, no file
    kwargs.setdefault("rpcs3_running", lambda: False)
    kwargs.setdefault("sdl_names", lambda: [])                                # never SDL in a test
    kwargs.setdefault("open_url", lambda url: True)
    # Start game: Steam takes the address at once and the game runs (never the real Steam in a test)
    kwargs.setdefault("steam_play", lambda url, open_url, started: steam.play(
        url, open_url, lambda: True, ready=lambda: True, sleep=lambda seconds: None))
    return MainWindow(**folders, steam_closed=lambda change: (closed.append(1), change())[0] and False,
                      steam_running=lambda: False, **kwargs)


def test_before_installing(qapp, folders):
    window = _window(folders)
    assert window.pill.text() == "Not installed"
    # The state alone, in the words every manager uses (owner, 07-11-2026); what Install does in the tip.
    assert window.emulator_state.text() == "Not installed. Install it with the Install button." and window.firmware_state.text() == "Uninstalled."
    assert f"Install downloads RPCS3 {emulator.VERSION}" in window.emulator_state.toolTip()
    assert window.install_pill.isEnabled() and not window.remove_pill.isEnabled()
    assert not window.rpcs3_button.isEnabled()
    assert window.refresh_pill.isEnabled()
    assert not window.package_pill.isEnabled()
    assert [window.table.item(r, 1).text() for r in range(window.table.rowCount())] == ["One", "Two"]   # Games/PS3 and RPCS3's own
    assert [window.tabs.tabText(i) for i in range(window.tabs.count())] == ["Your games", "Start game",
                                                                            "Start in Steam", "Memory cards",
                                                                            "View logs", "Clear logs"]
    # The owner's order (20-11-2026), as PS5 shadPS4 Manager's: the version, Install, Uninstall and Refresh in the
    # header, the games' pills, Available in Steam and Play time under it. The Your games box went.
    assert [b.caption.text() for b in window.header_pills] == ["RPCS3 version", "Install", "Uninstall",
                                                               "Click to refresh"]
    assert [b.caption.text() for b in window.second_row] == ["Install", "Uninstall", "Available in Steam", "Account", "Play time"]
    assert not hasattr(window, "games_box") and not hasattr(window, "remove_game_button")
    # Two columns under the pills: the states, each name with a colon, and the installed version beside them
    names = [w.text() for w in window.centralWidget().findChildren(QLabel)
             if w.text().endswith(":") and w.styleSheet() == "font-weight:700;"]
    assert names == ["RPCS3:", "Firmware:", "Disc games:", "PKG games:", "RPCN:", "Installed version:", "Recording:",
                     "Screenshot:"]
    assert window.version_state.text() == "—"
    for name in ("play_button", "firmware_box", "refresh_button", "install_button", "remove_button",
                 "firmware_button", "folder_button", "forget_button", "forget_pill", "folders_state",
                 "firmware_pill", "folder_pill"):                                   # the last two: fixed folders
        assert not hasattr(window, name), name                               # gone (the PCSX2 pattern, the owner)
    # The action pills: what it is for in large type, what the pill does under it, the header pills' size and all
    # one width (owner, 24-10-2026: Games Install in place of Remove folder, which is a link in the Disc games line).
    assert [(p.value.text(), p.caption.text()) for p in window.actions] == [
        ("Games", "Install"), ("Games", "Uninstall"), ("RPCN", "Account")]
    assert [(p.value.text(), p.caption.text()) for p in window.header_pills[1:3]] == [
        ("RPCS3", "Install"), ("RPCS3", "Uninstall")]
    assert all(p.sizeHint().height() == window.refresh_pill.sizeHint().height() for p in window.actions)
    window.show()                                       # spread over the width: all one width, no gap at the end
    window.centralWidget().layout().activate()
    assert len({p.width() for p in window.second_row}) <= 2            # equal but for a pixel of rounding
    assert abs(window.tabs.tabBar().tabRect(0).height() - window.install_pill.height()) <= 2   # tabs as big
    assert window.time_box.geometry().right() >= window.tabs.geometry().right() - 1    # Play time, the row's last
    assert len({p.width() for p in window.header_pills}) <= 2       # the header's pills spread the same way
    assert window.refresh_pill.geometry().right() >= window.tabs.geometry().right() - 1
    window.centralWidget().layout().activate()
    # The states as round symbols, the info symbol last, at the right end (owner, 04-12-2026)
    end = window.refresh_pill.mapTo(window, window.refresh_pill.rect().topRight()).x()
    assert abs(window.about.mapTo(window, window.about.rect().topRight()).x() - end) <= 2
    assert window.pill.x() < window.controller.x() < window.steam_state.x() < window.rpcn_pill.x() < window.about.x()
    assert "RPCS3's release notes" in window.about.text_ and emulator.RELEASE_PAGE in window.about.text_
    assert ">Wiki</a>" in window.about.text_ and "Manual" not in window.about.text_
    assert "Game Mode" not in window.about.text_
    window.close()


def test_installed_with_firmware_and_games(qapp, folders):
    _install(folders["home"])
    window = _window(folders)
    assert window.pill.text() == "No firmware"
    assert window.rpcs3_button.isEnabled()
    # The state alone, what to do behind the info symbol (owner, 11-11-2026).
    assert window.firmware_state.text() == "Uninstalled."
    assert "playstation.com" in window.firmware_info.text_
    assert ">PlayStation's firmware page</a>" in window.firmware_info.text_
    assert "Download PS3UPDAT.PUP" in window.firmware_info.text_ and "Games/PS3/Firmware" in window.firmware_info.text_
    _firmware(folders["rpcs3_home"])
    window.refresh()
    assert window.pill.text() == "Ready"
    # The state lines are short (owner, 11-11-2026), the rest in the tips.
    assert window.firmware_state.text() == "<b>4.92</b>"
    assert window.firmware_state.toolTip().startswith("PS3 firmware 4.92 in RPCS3's firmware folder: ")
    assert str(folders["rpcs3_home"] / "dev_flash") in window.firmware_state.toolTip()     # the path as the tip
    assert window.emulator_box.value.text() == emulator.LANDMARK
    assert window.emulator_state.text() == "Installed. Uninstall with the Uninstall button."
    assert window.emulator_state.toolTip() == f"RPCS3 {emulator.VERSION}, the build this version of the app was tried with"
    # PKG games: RPCS3's games folder within its own folder, the count in the tip (owner, 24-10-2026).
    assert window.pkg_state.text() == "<b>dev_hdd0/game/</b>"
    assert window.pkg_state.toolTip().startswith(
        f"1 game(s) installed in RPCS3's games folder: {folders['rpcs3_home'] / 'dev_hdd0' / 'game'}\n")
    assert "Install takes the folder with your .pkg files" in window.pkg_state.toolTip()
    assert window.disc_state.text().endswith("Games/PS3</b>") and "1 disc game(s) found" in window.disc_state.toolTip()
    assert window.table.rowCount() == 2 and window.steam_box.value.text() == "0"
    assert not window.install_pill.isEnabled() and window.remove_pill.isEnabled() and window.package_pill.isEnabled()
    head = window.table.horizontalHeader().model()
    assert [head.headerData(c, Qt.Orientation.Horizontal) for c in range(6)] == [
        "In Steam", "Game title", "ID", "Version", "Folder", "Screen setting"]
    assert window.table.item(1, 2).text() == "NPUB00002" and window.table.item(1, 4).text() == "NPUB00002"
    assert window.table.item(1, 4).toolTip() == str(folders["rpcs3_home"] / "dev_hdd0" / "game" / "NPUB00002")
    assert window.table.item(0, 2).text() == "BLUS00001"                        # the disc game in Games/PS3 first
    assert not window.steam_button.isEnabled()                                  # nothing to change
    window.close()


def test_rpcs3_is_set_up_once_installed(qapp, folders, tmp_path):
    """Before RPCS3 is installed nothing is written; then its GUI settings get what the app owns (its welcome dialog
    and its update check off) and, with a controller connected, player 1 goes on it as SDL names it. While RPCS3
    runs its files are left alone, and a pad file RPCS3 wrote itself too."""
    from test_run_wrapper import DS4_AND_STEAM
    gui = folders["rpcs3_home"] / userdata.GUI_SETTINGS
    pads = folders["rpcs3_home"] / userdata.INPUT_CONFIG
    devices = tmp_path / "devices"
    devices.write_text(DS4_AND_STEAM)
    asked = []

    def sdl_names():
        asked.append(1)
        return ["DualShock 4 Wireless Controller"]
    window = _window(folders, devices=devices, sdl_names=sdl_names)
    assert not gui.exists() and not pads.exists() and asked == []
    window.close()
    _install(folders["home"])
    running = [True]
    window = _window(folders, devices=devices, sdl_names=sdl_names, rpcs3_running=lambda: running[0])
    assert not gui.exists() and not pads.exists() and asked == []
    running[0] = False
    window.refresh()
    assert gui.read_text() == ("[main_window]\ninfoBoxEnabledWelcome=false\nconfirmationBoxExitGame=false\n\n"
                               "[Meta]\ncheckUpdateStart=false\n"
                               "currentStylesheet=Darker Style by TheMitoSan\n")      # the suite's theme is dark
    assert asked == [1] and pads.read_text().startswith(userdata.PAD_MARK)
    assert '  Device: "DualShock 4 Wireless Controller 1"' in pads.read_text()
    assert "    Cross: South" in pads.read_text() and "Player 2 Input" not in pads.read_text()
    lines = window.output.toPlainText().splitlines()
    assert lines[-2].endswith("RPCS3 set up: its welcome dialog off, its exit question off, its own update check off, its dark style.")
    assert lines[-1].endswith("RPCS3 set up: player 1 on DualShock 4 Wireless Controller 1.")
    window.refresh()                                                            # nothing more to do or ask
    assert asked == [1] and len(window.output.toPlainText().splitlines()) == len(lines)
    window.show_controller()
    assert asked == [1]
    # The controllers change: asked again, the file rewritten.
    devices.write_text(DS4_AND_STEAM.replace("Wireless Controller", "Other Pad"))
    window.show_controller()
    assert asked == [1, 1] and '  Device: "DualShock 4 Wireless Controller 1"' in pads.read_text()   # SDL's name
    # A file RPCS3 wrote itself (no mark of the app's) is never touched; RPCS3's GUI settings keep the rest.
    pads.write_text("Player 1 Input:\n  Handler: DualSense\n  Device: DualSense Pad #1\n")
    gui.write_text("[main_window]\ngeometry=@ByteArray(x)\ninfoBoxEnabledWelcome=true\n")
    devices.write_text(DS4_AND_STEAM)
    window.refresh()
    assert pads.read_text().startswith("Player 1 Input:\n  Handler: DualSense") and asked == [1, 1]
    assert gui.read_text() == ("[main_window]\ngeometry=@ByteArray(x)\ninfoBoxEnabledWelcome=false\nconfirmationBoxExitGame=false\n\n"
                               "[Meta]\ncheckUpdateStart=false\ncurrentStylesheet=Darker Style by TheMitoSan\n")
    window.close()


def test_without_sdl3_the_kernels_names_are_used(qapp, folders, tmp_path):
    from test_run_wrapper import DS4_AND_STEAM
    _install(folders["home"])
    devices = tmp_path / "devices"
    devices.write_text(DS4_AND_STEAM)
    window = _window(folders, devices=devices, sdl_names=lambda: None)
    text = (folders["rpcs3_home"] / userdata.INPUT_CONFIG).read_text()
    assert '  Device: "Sony Interactive Entertainment Wireless Controller 1"' in text
    assert "SDL3 was not found to ask" in window.running.text()
    window.close()


def test_packages_installed_through_rpcs3_without_its_window(qapp, folders, tmp_path):
    """Games Install runs RPCS3 headless once per file (--headless --installpkg; owner, 24-10-2026): the licenses
    first, then the packages, the updates last (a fake RPCS3 that writes RPCS3's log lines and the files RPCS3
    would); the result comes from RPCS3's log and the state follows. A folder without a package or license is
    refused here, a subfolder's files are not RPCS3's to take, and nothing runs while RPCS3 does."""
    _install(folders["home"])
    args = tmp_path / "args"
    rpcs3_log = tmp_path / "cache" / "rpcs3" / "RPCS3.log"
    rpcs3_log.parent.mkdir(parents=True)
    hdd0 = folders["rpcs3_home"] / "dev_hdd0"
    ready = make_hdd_game(tmp_path / "ready" / "NPUB00003", "Three", "NPUB00003").parent.parent
    folders["run"].write_text(f"""#!/bin/sh
echo "$@" >> "{args}"
case "$3" in
  *.rap) mkdir -p "{hdd0}/home/00000001/exdata" && cp "$3" "{hdd0}/home/00000001/exdata/"
         printf '·S 0:00:00.1 GUI: Successfully copied rap file: %s\\n' "$(basename "$3")" > "{rpcs3_log}" ;;
  *Game.PKG) cp -r "{ready}" "{hdd0}/game/"
         printf '·S 0:01:00.1 GUI: Successfully installed %s (title_id=NPUB00003, title=Three, version=01.00).\\n' \\
             "$3" > "{rpcs3_log}" ;;
  *) printf '·E 0:00:00.3 GUI: Cannot install invalid package: %s\\n' "''" > "{rpcs3_log}" ;;
esac
""")
    folders["run"].chmod(0o755)
    running = [False]
    window = _window(folders, rpcs3_log=rpcs3_log, rpcs3_running=lambda: running[0])
    window.install_packages(tmp_path / "Games" / "PS3")                                 # disc games only
    assert window.running.text() == "No .pkg, .rap or .edat file in PS3." and not args.exists()
    packages = tmp_path / "pkgs"
    (packages / "sub").mkdir(parents=True)
    (packages / "Game.PKG").write_bytes((FIXTURES / "game.pkg.head").read_bytes())
    (packages / "A-Update.pkg").write_bytes((FIXTURES / "update.pkg.head").read_bytes())  # by name, first
    (packages / "sub" / "Other.pkg").write_bytes((FIXTURES / "dlc.pkg.head").read_bytes())  # not RPCS3's
    (packages / "Game.rap").write_bytes(b"\0" * 16)
    running[0] = True
    window.install_packages(packages)
    assert window.running.text() == RUNNING_INSTALL and not args.exists()
    running[0] = False
    window.install_packages(packages)
    assert window.running.text().startswith("RPCS3 installs 2 package(s) and 1 license(s) from pkgs, without its "
                                            "window…")
    assert not window.package_pill.isEnabled() and not window.install_pill.isEnabled()
    _wait(window, qapp)
    assert args.read_text().splitlines() == [f"--headless --installpkg {packages / 'Game.rap'}",
                                             f"--headless --installpkg {packages / 'Game.PKG'}",
                                             f"--headless --installpkg {packages / 'A-Update.pkg'}"]
    assert window.running.text() == ("1 game(s) installed in RPCS3: Three (NPUB00003); 1 license(s) copied into "
                                     f"RPCS3; 1 file(s) that are no PS3 package. RPCS3's log: {rpcs3_log}")
    assert window.pkg_state.text() == "<b>dev_hdd0/game/</b>" and window.table.rowCount() == 3
    assert window.package_pill.isEnabled()
    window.close()


def test_what_an_install_says(tmp_path):
    """The message after an install: RPCS3's log first, the files that came when the log says nothing."""
    log = tmp_path / "RPCS3.log"
    report = userdata.InstallReport()
    assert install_message(report, 0, 0, "pkgs", log) == (False, f"RPCS3 installed nothing from pkgs. RPCS3's log: {log}")
    assert install_message(report, 1, 2, "pkgs", log) == (True, "1 game(s) installed in RPCS3; 2 license(s) copied "
                                                                "into RPCS3.")
    report = userdata.InstallReport(installed=[("Three", "NPUB00003"), ("Four", "")], copied=["a.rap"],
                                    failed=[("Five", "NPUB00005")], not_copied=["b.edat"])
    ok, text = install_message(report, 2, 1, "pkgs", log)
    assert not ok and text == ("2 game(s) installed in RPCS3: Three (NPUB00003), Four; 1 license(s) copied into "
                               "RPCS3; 1 package(s) RPCS3 could not install: Five (NPUB00005); 1 license(s) RPCS3 "
                               f"could not copy: b.edat. RPCS3's log: {log}")


def test_bazzites_volume_for_rpcs3(qapp, folders, tmp_path):
    """The volume Bazzite remembers for RPCS3 (WirePlumber's stream-properties): said once while RPCS3 is muted
    there (found on the board, 24-10-2026), with Unmute in the row under the games (owner, 29-11-2026)."""
    state = tmp_path / "state" / "wireplumber" / "stream-properties"
    state.parent.mkdir(parents=True)
    window = _window(folders, sound_state=state)
    assert window.unmute_button.isHidden() and window.running.text() != SOUND_MUTED
    state.write_text('[stream-properties]\nOutput/Audio:application.name:RPCS3={"volume":1.000000, "mute":true, '
                     '"channelVolumes":[1.000000, 1.000000], "channelMap":["FL", "FR"]}\n')
    window.refresh()
    assert window.running.text() == SOUND_MUTED and not window.unmute_button.isHidden()
    assert "Unmute under Your games" in SOUND_MUTED and "Settings" not in SOUND_MUTED
    window.say("something else")
    window.refresh()
    assert window.running.text() == "something else"                            # said once
    state.write_text('[stream-properties]\nOutput/Audio:application.name:RPCS3={"volume":0.700000, "mute":false}\n')
    window.refresh()
    assert window.unmute_button.isHidden()
    assert window.output.toPlainText().count("muted in Bazzite") == 1
    window.close()


def test_each_games_screen(qapp, folders, tmp_path):
    """The Screen setting column: 16:9 (RPCS3's default), 4:3 or Fill screen, kept in the game's own settings in
    RPCS3 (custom_configs); a file RPCS3 wrote keeps its other lines; nothing is written while RPCS3 runs."""
    _install(folders["home"])
    running = [False]
    window = _window(folders, rpcs3_running=lambda: running[0])
    rows = {window.table.item(r, 1).text(): r for r in range(window.table.rowCount())}
    one = window.table.cellWidget(rows["One"], 5)
    assert [one.itemText(i) for i in range(one.count())] == ["16:9", "4:3", "Fill screen"]
    assert one.currentData() == userdata.WIDE
    path = userdata.game_config(folders["rpcs3_home"], "BLUS00001")
    assert path == folders["rpcs3_home"] / "custom_configs" / "config_BLUS00001.yml"
    one.setCurrentIndex(one.findData(userdata.FILL))
    assert path.read_text() == "Video:\n  Stretch To Display Area: true\n  Aspect ratio: 16:9\n"
    assert window.running.text() == "One: Fill screen."
    path.write_text("Core:\n  PPU Decoder: Recompiler (LLVM)\nVideo:\n  Aspect ratio: 16:9\n  Renderer: Vulkan\n"
                    "  Stretch To Display Area: false\n")                     # as RPCS3's own window writes it
    window.refresh()
    one = window.table.cellWidget(rows["One"], 5)
    assert one.currentData() == userdata.WIDE
    one.setCurrentIndex(one.findData(userdata.NARROW))
    assert path.read_text() == ("Core:\n  PPU Decoder: Recompiler (LLVM)\nVideo:\n  Aspect ratio: 4:3\n"
                                "  Renderer: Vulkan\n  Stretch To Display Area: false\n")
    running[0] = True
    one = window.table.cellWidget(rows["One"], 5)
    one.setCurrentIndex(one.findData(userdata.FILL))
    assert window.running.text() == RUNNING
    assert userdata.read_screen(path) == userdata.NARROW                        # unchanged
    assert window.table.cellWidget(rows["One"], 5).currentData() == userdata.NARROW
    window.close()


def test_the_steam_link(qapp, folders):
    """The info symbol under the games (owner, 18-11-2026, in place of the line of text): a click shows what the
    boxes, Screen setting and Start game do, and Steam in it is a link the app opens itself (Steam starts when it
    does not run)."""
    import re
    opened = []
    window = _window(folders, open_url=lambda url: (opened.append(url), True)[1])
    assert not hasattr(window, "steam_hint")
    window.show()
    window.steam_info.click()
    label = window.steam_info.popup.findChild(QLabel)
    assert re.sub(r"<[^>]+>", "", label.text()) == ("A checkmark before a game adds the game to Steam. Screen setting "
                                                    "sets how it fills the screen. When you click Start in Steam, the "
                                                    "game starts from Steam. Start game starts it directly, without "
                                                    "Steam.")
    assert f"href='{STEAM_URL}'" in label.text() and not label.openExternalLinks()
    label.linkActivated.emit(STEAM_URL)
    assert opened == [STEAM_URL] and "Steam was opened." in window.output.toPlainText()
    window.close()
    window = _window(folders, open_url=lambda url: False)
    window.open_steam()
    assert window.running.text() == "Steam could not be opened: xdg-open is missing."
    window.close()


def test_the_controller_state(qapp, folders, tmp_path):
    """In the title row: whether a controller is connected, from the kernel's list, looked at again every few
    seconds (owner, 24-10-2026: a controller switched off by its idle timer left a game without one)."""
    from test_run_wrapper import DS4_AND_STEAM, STEAM_ONLY
    devices = tmp_path / "devices"
    devices.write_text(STEAM_ONLY)
    window = _window(folders, devices=devices)
    assert window.controller.text() == "No controller" and window.controller.kind == "warn"
    assert "wake it" in window.controller.toolTip() and window.controller_timer.isActive()
    assert window.controller_timer.interval() == window.CONTROLLER_POLL
    devices.write_text(DS4_AND_STEAM)
    window.show_controller()                                                    # as the timer does
    assert window.controller.text() == "Controller connected" and window.controller.kind == "ok"
    assert "Sony Interactive Entertainment Wireless Controller" in window.controller.toolTip()
    assert "Share + Options together open RPCS3's menu" in window.controller.toolTip()   # the way out of a game
    devices.unlink()
    window.show_controller()
    assert window.controller.text() == "No controller"
    window.close()
    assert not window.controller_timer.isActive()


def test_the_play_time_in_the_header(qapp, folders):
    """The time spent in all games together, as RPCS3 counts it in persistent_settings.dat (milliseconds per
    serial), with each game in the tip; a dash while there is none."""
    _install(folders["home"])
    window = _window(folders)
    assert window.time_box.value.text() == "—" and "none yet" in window.time_box.toolTip()
    (folders["rpcs3_home"] / "GuiConfigs").mkdir(exist_ok=True)              # the app's set-up made it already
    (folders["rpcs3_home"] / "GuiConfigs" / "persistent_settings.dat").write_text(
        "[Playtime]\nNPUB00002=1482000\nBLUS99999=2400000\nBLUS00000=0\n\n"
        "[LastPlayed]\nNPUB00002=2026-10-24T20:15:30\nBLUS99999=October 23, 2026\n")
    window.refresh()
    assert window.time_box.value.text() == "1 h 4 min"
    tip = window.time_box.toolTip().splitlines()
    assert tip[1] == "BLUS99999: 40 min, last played 23-10-2026 00:00"
    assert tip[2] == "Two: 24 min 42 s, last played 24-10-2026 20:15"           # named from the table
    assert len(tip) == 3                                                        # a game never played is left out
    window.close()


def test_rpcs3_updated_itself(qapp, folders):
    _install(folders["home"])
    emulator.appimage(folders["home"]).write_bytes(b"another build")
    window = _window(folders)
    assert window.emulator_state.text() == "Installed. Uninstall with the Uninstall button."
    assert "updated itself" in window.emulator_state.toolTip() and window.emulator_box.value.text() == "other"
    assert window.install_pill.isEnabled()                                    # puts the pinned build back
    window.close()


def test_the_apps_own_game_folders(qapp, folders, tmp_path, monkeypatch):
    """The disc games are put in Games/PS3 in the home folder, made with its Firmware folder when the app opens, and
    in Games/PS3 on a removable drive that has one (owner, 03-11-2026: fixed folders, no folder choosing); no folder
    is chosen or remembered any more."""
    monkeypatch.setenv("HOME", str(tmp_path))
    _install(folders["home"])
    make_disc_game(tmp_path / "sd" / "Games" / "PS3" / "three", "Three", "BLUS00003")
    (tmp_path / "stick").mkdir()                                                # a drive without the folder
    window = _window({**folders, "drives": lambda: [tmp_path / "sd", tmp_path / "stick", tmp_path / "gone"]})
    assert window.folders == [tmp_path / "Games" / "PS3", tmp_path / "sd" / "Games" / "PS3"]
    assert (tmp_path / "Games" / "PS3" / "Firmware").is_dir()                  # made for the PUP
    assert [window.table.item(r, 1).text() for r in range(3)] == ["One", "Three", "Two"]
    text = window.disc_state.text()
    assert text == "<b>~/Games/PS3</b>, <b>~/sd/Games/PS3</b>"                 # what goes there: the info symbol
    assert window.disc_state.toolTip() == "~/Games/PS3\n~/sd/Games/PS3\n2 disc game(s) found."
    assert window.disc_info.text_.startswith("Drop your games in ~/Games/PS3, each in a folder of its own")
    assert "Games/PS3 folder is also checked" in window.disc_info.text_ and str(tmp_path) not in window.disc_info.text_
    assert "folders" not in window.settings.DEFAULTS and "forget:" not in text
    window.close()


def test_the_firmware_is_taken_from_the_apps_folder(qapp, folders, tmp_path, monkeypatch):
    """A PUP put in Games/PS3/Firmware is given to RPCS3 by itself once RPCS3 is installed (owner, 03-11-2026): once
    per file as it is, not while RPCS3 runs, and not when its version is installed already."""
    monkeypatch.setenv("HOME", str(tmp_path))
    _install(folders["home"])
    log = tmp_path / "args"
    folders["run"].write_text(f'#!/bin/sh\necho "$@" > "{log}"\n')
    folders["run"].chmod(0o755)
    pup = library.firmware_home(tmp_path) / "PS3UPDAT.PUP"
    pup.parent.mkdir(parents=True, exist_ok=True)
    pup.write_bytes(_pup("4.92"))
    running = [True]
    window = _window(folders, rpcs3_running=lambda: running[0])
    assert not log.exists() and window.settings.get("firmware_given") == ""      # RPCS3 runs: nothing yet
    running[0] = False
    window.refresh()
    deadline = time.monotonic() + 10
    while not log.exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert log.read_text().strip() == f"--headless --installfw {pup}"
    assert window.settings.get("firmware_given") == library.file_key(pup)
    assert "PS3 firmware 4.92 found in ~/Games/PS3/Firmware: given to RPCS3." in window.output.toPlainText()
    _wait(window, qapp)
    log.unlink()
    window.refresh()
    assert not log.exists()                                                     # the same file: not given again
    _firmware(folders["rpcs3_home"])
    pup.write_bytes(_pup("4.92") + b"x")                                        # changed, but 4.92 is installed
    window.refresh()
    assert not log.exists() and window.settings.get("firmware_given") == library.file_key(pup)
    pup.write_bytes(_pup("4.91"))                                               # older: nothing asks, not given
    window.refresh()
    assert not log.exists() and window.settings.get("firmware_given") == library.file_key(pup)
    assert "PS3 firmware 4.91 in ~/Games/PS3/Firmware is older than the installed 4.92: not given to RPCS3." \
        in window.output.toPlainText()
    window.close()


def test_a_disc_game_rpcs3_cannot_start(qapp, folders, tmp_path):
    _install(folders["home"])
    (tmp_path / "Games" / "PS3" / "one" / "PS3_DISC.SFB").unlink()
    window = _window(folders)
    folder = window.table.item(0, 4)
    assert "PS3_DISC.SFB" in folder.toolTip() and folder.foreground().color().name() == style.BAD.lower()
    assert str(tmp_path / "Games" / "PS3" / "one") in folder.toolTip()
    window.close()


def test_install_runs_off_the_window(qapp, folders, monkeypatch):
    payload = b"#!/bin/sh\n"
    monkeypatch.setattr(emulator, "SHA256", hashlib.sha256(payload).hexdigest())
    monkeypatch.setattr(emulator, "SIZE", len(payload))
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    window = _window(folders, fetch=lambda url, dest, progress=None: dest.write_bytes(payload))
    window.on_install()
    assert not window.install_pill.isEnabled() and not window.refresh_pill.isEnabled()        # busy
    _wait(window, qapp)
    assert window.running.text() == f"RPCS3 {emulator.VERSION} is installed."
    assert window.version == emulator.VERSION and window.pill.text() == "No firmware"
    assert window.refresh_pill.isEnabled()
    window.close()


def test_the_firmware_installed_through_rpcs3_without_its_window(qapp, folders, tmp_path):
    """--headless --installfw (owner, 11-11-2026: RPCS3's window and its Success! box should not come up), as the
    window's job; the result from RPCS3's log, as its HandlePupInstallation writes it."""
    _install(folders["home"])
    args, rpcs3_log = tmp_path / "args", tmp_path / "cache" / "rpcs3" / "RPCS3.log"
    rpcs3_log.parent.mkdir(parents=True)
    version = folders["rpcs3_home"] / "dev_flash" / "vsh" / "etc" / "version.txt"
    folders["run"].write_text(f"""#!/bin/sh
echo "$@" > "{args}"
case "$3" in
  *good*) mkdir -p "{version.parent}" && printf 'release:04.9200:\\n' > "{version}"
          printf '·S 0:00:01.0 GUI: Successfully installed PS3 firmware version 4.92.\\n' > "{rpcs3_log}" ;;
  *) printf '·E 0:00:00.1 GUI: Error while installing firmware: TAR contents are invalid.\\n' > "{rpcs3_log}" ;;
esac
""")
    folders["run"].chmod(0o755)
    window = _window(folders, rpcs3_log=rpcs3_log)
    bad = tmp_path / "bad" / "PS3UPDAT.PUP"
    window.install_firmware(bad)
    assert "without its window" in window.running.text()
    _wait(window, qapp)
    assert args.read_text().strip() == f"--headless --installfw {bad}"
    assert window.running.text().startswith("RPCS3 did not install PS3UPDAT.PUP: TAR contents are invalid.")
    assert window.firmware == ""
    good = tmp_path / "good" / "PS3UPDAT.PUP"
    window.install_firmware(good)
    _wait(window, qapp)
    assert window.firmware == "4.92" and window.running.text() == "PS3 firmware 4.92 is installed."
    assert window.firmware_state.text() == "<b>4.92</b>"
    window.close()


def test_rpcs3s_window(qapp, folders, tmp_path):
    """RPCS3 settings opens RPCS3's own window through the run wrapper, for what the app does not set yet."""
    _install(folders["home"])
    log = tmp_path / "args"
    folders["run"].write_text(f'#!/bin/sh\necho "x$@" >> "{log}"\n')
    folders["run"].chmod(0o755)
    window = _window(folders)
    window.on_open_rpcs3()
    deadline = time.monotonic() + 10
    while not log.exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert log.read_text().splitlines() == ["x"]
    assert "RPCS3's own window was opened." in window.output.toPlainText()
    window.close()


def test_steam_added_and_taken_out(qapp, folders, monkeypatch):
    _install(folders["home"])
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    closed = []
    window = _window(folders, closed=closed)
    window.table.item(0, 0).setCheckState(Qt.CheckState.Checked)
    assert window.steam_button.isEnabled()
    add, remove = window.steam_plan()
    assert [g.title for g in add] == ["One"] and remove == []
    window.on_update_steam()
    _wait(window, qapp)
    assert closed == [1] and window.running.text().startswith("1 game(s) in Steam")
    assert list(shortcuts.in_steam(folders["steam_dir"]).values()) == ["[PS3] One"]
    assert window.steam_box.value.text() == "1" and window.table.item(0, 0).checkState() == Qt.CheckState.Checked
    assert window.table.item(0, 0).toolTip() == "In Steam"
    window.table.item(0, 0).setCheckState(Qt.CheckState.Unchecked)
    add, remove = window.steam_plan()
    assert add == [] and [g.title for g in remove] == ["One"]
    window.on_update_steam()
    _wait(window, qapp)
    assert shortcuts.in_steam(folders["steam_dir"]) == {} and "1 taken out" in window.running.text()
    window.close()


def test_a_shortcut_named_before_the_system_prefix_is_renamed(qapp, folders, monkeypatch):
    """A shortcut named by the title alone, as before "[PS3] ": Update Steam is on for it and renames it, with
    its play time; the artwork under its old number goes."""
    _install(folders["home"])
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    window = _window(folders)
    game = window.games[0]
    old = steam.Change(shortcuts.entry(game, game.title, folders["run"], Path("/i.png")), shortcuts.for_game(game),
                       {"p": b"P"})
    steam.write_shortcuts(folders["steam_dir"], [old])
    config = steam.user_folders(folders["steam_dir"])[0]
    values = steam.read_vdf((config / "shortcuts.vdf").read_bytes())
    values["shortcuts"]["0"]["LastPlayTime"] = 1750000000
    (config / "shortcuts.vdf").write_bytes(steam.write_vdf(values))
    window.refresh()
    assert window.table.item(0, 0).checkState() == Qt.CheckState.Checked and window.steam_button.isEnabled()
    window.on_update_steam()
    _wait(window, qapp)
    [item] = steam.shortcuts(folders["steam_dir"])
    assert item["AppName"] == f"[PS3] {game.title}" and item["LastPlayTime"] == 1750000000
    assert not list((config / "grid").glob(f"{old.number}*")) and not window.steam_button.isEnabled()
    window.close()


def test_a_shortcut_of_a_game_no_longer_found_is_taken_out(qapp, folders):
    _install(folders["home"])
    gone = Game(Path("/old/games/gone/PS3_GAME/USRDIR/EBOOT.BIN"), "Gone", disc=True)
    steam.write_shortcuts(folders["steam_dir"], shortcuts.changes([gone], [], folders["run"], Path("/i.png"), {},
                                                                  art=False))
    window = _window(folders)
    add, remove = window.steam_plan()
    assert add == [] and [(str(g.eboot), g.title) for g in remove] == [(str(gone.eboot), "[PS3] Gone")]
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
    assert "install PS5 RPCS3 Manager through the portal first" in window.running.text()
    assert not window.worker.running
    window.close()


def test_the_blue_look(qapp, folders):
    _install(folders["home"])
    window = _window(folders)
    OUTLINE = style.OUTLINE                             # silver, the managers' black design
    assert style.BLUE in window.styleSheet()
    assert window.covers_button.property("primary") is None and window.steam_button.property("primary")
    assert window.rpcs3_button.property("primary") is None
    assert style.BLUE in window.emulator_box.styleSheet() and style.BLUE in window.refresh_pill.styleSheet()
    for pill in (*window.header_pills, *window.actions):
        sheet = pill.styleSheet()                       # the blue left edge only, also under the mouse (owner)
        assert sheet.rfind(f"border-left-color:{style.BLUE}") > sheet.rfind(OUTLINE) >= 0, pill.caption.text()
        assert style.HOVER_SHEEN in sheet and style.BLUE_TINT not in sheet
    assert all(p.value.styleSheet() == window.refresh_pill.value.styleSheet() for p in window.actions)  # same type
    assert "QTabBar::tab" in window.styleSheet() and "QComboBox" in window.styleSheet()
    # The Refresh pill has the keyboard focus when the window opens; it looks as the boxes beside it all the same
    # (owner, 24-10-2026: it showed another background color).
    window.show()
    qapp.processEvents()
    assert window.focusWidget() is window.emulator_box           # the header's first pill, since 20-11-2026
    image = window.grab().toImage()
    for widget in (window.refresh_pill, window.emulator_box):
        corner = widget.mapTo(window, widget.rect().topLeft())
        samples = [image.pixelColor(corner.x() + widget.width() - 6, corner.y() + dy).name()
                   for dy in (6, widget.height() // 2, widget.height() - 6)]
        if widget is window.refresh_pill:
            refresh = samples
        else:
            assert samples == refresh
    window.close()


def test_a_newer_rpcs3_is_mentioned(qapp, folders):
    from bazzite_console_core.updates import ReleaseInfo
    _install(folders["home"])
    release = ReleaseInfo("0.0.44", "v0.0.44", "https://github.com/RPCS3/rpcs3/releases/tag/v0.0.44", "2026-11-30")
    window = _window(folders, newer_release=lambda: release)
    deadline = time.monotonic() + 10
    while window.newer is None and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    tip = window.emulator_state.toolTip()                   # the line stays the state; the tip and the log say
    assert window.emulator_state.text() == "Installed. Uninstall with the Uninstall button."
    assert "RPCS3 0.0.44 is out (2026-11-30)" in tip and "releases/tag/v0.0.44" in tip
    assert "RPCS3 0.0.44 is out (2026-11-30)" in window.output.toPlainText()
    assert window.install_pill.isEnabled() is False                                # it never installs that one
    window.close()


def test_the_log_tab(qapp, folders, tmp_path):
    """What the window says goes to the Log tab with the time, after what the log file held already."""
    folders["log_path"].write_text("24-10-2026 22:14:00 INFO PS5 RPCS3 Manager 0.9.0 started\n")
    _install(folders["home"])
    window = _window(folders)
    lines = window.output.toPlainText().splitlines()
    assert lines[0] == "24-10-2026 22:14:00 INFO PS5 RPCS3 Manager 0.9.0 started"
    assert len(lines) == 2 and lines[1].endswith(" INFO RPCS3 set up: its welcome dialog off, its exit question off, "
                                                 "its own update check off, its dark style.")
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
    log.write_text("18-11-2026 10:00:00 INFO PS5 RPCS3 Manager started\n")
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
    assert not hasattr(window, "settings_page")                               # the Settings tab went (29-11-2026)
    assert window.tabs.tabText(3) == "Memory cards" and window.tabs.widget(3) is window.saves_page
    assert window.time_box.caption.text() == "Play time" and window.time_box.y() == window.account_pill.y()
    assert window.time_box.x() > window.account_pill.x() and abs(window.time_box.width()
                                                                 - window.second_row[0].width()) <= 1
    assert bar.count() == 6 and len({bar.tabRect(i).width() for i in range(6)}) <= 2    # equal but for a pixel
    assert not bar.drawBase()
    assert bar.tabRect(0).left() <= 1 and abs(bar.tabRect(5).right() - (window.tabs.width() - 1)) <= 1
    # The version and the two links behind the info symbol, in silver (owner, 04-12-2026)
    lines = re.sub(r"<(?!br>)[^>]+>", "", window.about.text_).split("<br>")
    assert lines == [APP_NAME, f"Version {__version__}", "RPCS3's release notes · Wiki"]
    assert f"href='{emulator.RELEASE_PAGE}'" in window.about.text_ and style.SILVER in window.about.text_
    assert window.about.width() == 28 and window.about.border() == style.SILVER
    assert [label.text() for label in window.record_keys] == [
        "Recording:", "F8 = 30 fps. F9 = 60 fps. F10 = Stop.", "Screenshot:", "F11."]       # under Installed version
    assert all(label.isVisible() for label in window.record_keys)                   # a KDE desktop (conftest)
    window.close()


def _rpcn_on(folders) -> None:
    from rpcs3_manager import rpcn
    rpcn.save_account(folders["rpcs3_home"], rpcn.Server("np.example"), "Player_1", "A" * 64, "0123456789ABCDEF", True)


def _rpcn_pill(window, qapp, text: str) -> bool:
    deadline = time.monotonic() + 10
    while window.rpcn_pill.text() != text and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    return window.rpcn_pill.text() == text


def test_rpcn_off_online_offline(qapp, folders):
    """RPCN (owner, 18-11-2026: as PS5 shadPS4 Manager's shadNet): the Account pill, the RPCN line with the name that
    signs in, and beside the app's state RPCN Off, Online when the server answers (asked, not signed in) or
    Offline."""
    from conftest import FakeRpcn
    window = _window(folders)
    assert (window.account_pill.value.text(), window.account_pill.caption.text()) == ("RPCN", "Account")
    assert window.account_pill.isEnabled() and window.rpcn_state.text() == "Off"
    assert window.rpcn_pill.text() == "RPCN Off" and window.rpcn_pill.kind == "neutral"
    window.close()
    _rpcn_on(folders)
    fake = FakeRpcn()
    window = _window(folders, rpcn_connect=fake.connect)
    assert window.rpcn_state.text() == "<b>Player_1</b>"
    assert window.rpcn_state.toolTip() == "Player_1 signs in to np.example when a game starts."
    assert _rpcn_pill(window, qapp, "RPCN Online") and window.rpcn_pill.kind == "ok"
    assert "signs in as Player_1" in window.rpcn_pill.toolTip() and fake.requests == []         # no sign-in
    window.close()

    def refused(address, timeout):
        raise ConnectionRefusedError(111, "Connection refused")
    window = _window(folders, rpcn_connect=refused)
    assert _rpcn_pill(window, qapp, "RPCN Offline") and window.rpcn_pill.kind == "bad"
    assert "could not be reached: Connection refused" in window.rpcn_pill.toolTip()
    window.close()


def test_rpcn_from_rpcs3_while_it_runs(qapp, folders, tmp_path):
    """While RPCS3 runs its log says whether it signed in; the server is not asked then."""
    _rpcn_on(folders)
    log = tmp_path / "RPCS3.log"
    log.write_text("·S 0:00:05.4 rpcn: You are now logged in RPCN(Player_1 | Player_1)!\n")

    def nowhere(address, timeout):
        raise AssertionError("the server is not asked while RPCS3 runs")
    window = _window(folders, rpcs3_running=lambda: True, rpcn_connect=nowhere, rpcs3_log=log)
    assert window.rpcn_pill.text() == "RPCN Online"
    assert "signed in to np.example as Player_1" in window.rpcn_pill.toolTip()
    log.write_text("·E 0:00:05.4 rpcn: Login error: invalid token!\n")
    window._watch_rpcn()
    assert window.rpcn_pill.text() == "RPCN Offline" and "invalid token" in window.rpcn_pill.toolTip()
    window.close()


def test_rpcn_set_up_from_the_window(qapp, folders, monkeypatch):
    from rpcs3_manager import rpcn, rpcn_dialog

    def fill_in(dialog):
        dialog.npid.setText("Player_1")
        dialog.password.setText("secret")
        dialog.use.setChecked(True)
        dialog.on_save()
        return dialog.result()
    monkeypatch.setattr(rpcn_dialog.RpcnDialog, "exec", fill_in)
    from conftest import FakeRpcn
    window = _window(folders, rpcn_connect=FakeRpcn().connect)
    window.on_rpcn()
    assert window.running.text() == "RPCN settings saved in RPCS3's own files."
    assert window.rpcn_state.text() == "<b>Player_1</b>" and rpcn.read_account(folders["rpcs3_home"]).signs_in
    assert "secret" not in window.output.toPlainText()
    window.close()



def test_covers_with_the_suites_key(qapp, folders, monkeypatch, tmp_path):
    """Steam artwork… keeps the suite's key; Update Steam then looks up the games and puts the cover on the
    portrait, and a game in Steam not looked up yet makes the button do something again."""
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
    assert window.running.text() == "The SteamGridDB key was changed."
    assert window.no_cover == {str(window.games[0].eboot)} and window.steam_button.isEnabled()
    window.on_update_steam()
    _wait(window, qapp)
    assert window.running.text().startswith("Covers: SteamGridDB had pictures for 1 of 1 game(s).\n1 game(s) in")
    assert not any("heroes/" in url or "logos/" in url for url in asked)        # the portrait alone
    assert "0123456789abcdef" not in window.output.toPlainText()
    number = shortcuts.entry(window.games[0], "[PS3] One", folders["run"], LOGO_PATH)["appid"] & 0xFFFFFFFF
    grid = steam.user_folders(folders["steam_dir"])[0] / "grid"
    assert QImage(str(grid / f"{number}p.png")).pixelColor(300, 450).name() == "#0000ff"
    assert window.no_cover == set() and not window.steam_button.isEnabled()
    window.close()


def test_another_build_installed_than_the_app_brings(qapp, folders):
    """The RPCS3 line shows the state alone (owner, 07-11-2026), the box the installed version's landmark (owner,
    24-10-2026: the box is not wide enough for the build), the advice in the tooltip and the log."""
    (folders["home"] / "0.0.43-20133").mkdir(parents=True)
    (folders["home"] / "0.0.43-20133" / emulator.MEMBER).write_text("")
    (folders["home"] / "current").symlink_to("0.0.43-20133")
    window = _window(folders)
    assert window.emulator_state.text() == "Installed. Uninstall with the Uninstall button." and window.emulator_box.value.text() == "0.0.43"
    assert window.emulator_state.toolTip() == ("RPCS3 0.0.43-20133 is in use; it was not tried on the board. This "
                                               f"version of the app was tried with {emulator.VERSION}: Install puts "
                                               "it back in use.")
    assert window.install_pill.isEnabled()
    window.refresh()
    assert window.output.toPlainText().count("Install puts it back in use") == 1                # once
    window.close()


def test_unmute_bazzites_volume(qapp, folders, tmp_path, monkeypatch):
    """Unmute in the row under the games (owner, 24-10-2026 beside Bazzite's volume, 29-11-2026 in the row): shown
    while RPCS3 is muted there only; a click runs core's unmute off the window and the row follows what WirePlumber
    stored; a failure is said in orange."""
    state = tmp_path / "state" / "wireplumber" / "stream-properties"
    state.parent.mkdir(parents=True)
    state.write_text('[stream-properties]\nOutput/Audio:application.name:RPCS3={"volume":1.000000, "mute":true}\n')
    window = _window(folders, sound_state=state)
    window.show()
    qapp.processEvents()
    assert window.unmute_button.isVisible()
    asked = []

    def unmute(name, path):
        asked.append((name, path))
        path.write_text('[stream-properties]\nOutput/Audio:application.name:RPCS3={"volume":1.000000, "mute":false}\n')
        return 1.0, False
    window.unmute = unmute
    window.unmute_button.click()
    deadline = time.monotonic() + 10
    while window.unmuting.running and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    qapp.processEvents()
    assert asked == [("RPCS3", state)]
    assert window.running.text() == "RPCS3's sound is on again in Bazzite's sound settings."
    assert not window.unmute_button.isVisible()

    def refused(name, path):
        from bazzite_console_core import sound
        raise sound.SoundError("pactl is not installed: Unmute needs PipeWire's PulseAudio tools (pactl and paplay).")
    state.write_text('[stream-properties]\nOutput/Audio:application.name:RPCS3={"volume":1.000000, "mute":true}\n')
    window.refresh()
    window.unmute = refused
    window.unmute_button.click()
    deadline = time.monotonic() + 10
    while window.unmuting.running and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    qapp.processEvents()
    assert window.running.text().startswith("pactl is not installed") and style.BAD in window.running.styleSheet()
    assert window.unmute_button.isVisible() and window.unmute_button.isEnabled()

    def broken(name, path):
        raise RuntimeError("no stream")
    monkeypatch.setattr(sys, "excepthook", lambda *exc: None)      # the app's log takes it: not in a test
    window.unmute = broken
    window.unmute_button.click()
    deadline = time.monotonic() + 10
    while window.unmuting.running and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    qapp.processEvents()
    assert window.running.text() == "It stopped on an error: no stream. The View logs tab has the details."
    assert window.unmute_button.isVisible() and window.unmute_button.isEnabled()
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
    assert game.title == "One" and window.remove_game_pill.isEnabled()
    target = tmp_path / "Games" / "PS3" / "one"
    assert target.exists()
    seen = []
    monkeypatch.setattr(KeepDialog, "exec", lambda self: (seen.append(self.items), QDialog.DialogCode.Rejected)[1])
    window.on_remove_game()
    assert [item.label for item in seen[0]] == ["one (the disc game's folder)"] and target.exists()
    assert window.running.text() == "Nothing was deleted."

    def keep_it(self):
        self.items[0].delete = False
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(KeepDialog, "exec", keep_it)
    window.on_remove_game()
    _wait(window, qapp)
    assert target.exists() and window.running.text() == "One: deleted nothing. Kept: one (the disc game's folder)."
    window.table.selectRow(0)
    monkeypatch.setattr(KeepDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    window.on_remove_game()
    _wait(window, qapp)
    assert not target.exists() and window.running.text() == "One: deleted one (the disc game's folder)."
    assert "One" not in [window.table.item(r, 1).text() for r in range(window.table.rowCount())]
    window.close()


def test_start_in_steam_starts_the_chosen_game_through_steam(qapp, folders, monkeypatch):
    """The Start in Steam tab (owner, 12-11-2026 as Start game, 29-11-2026 its own), a tab that is a button: a click
    starts the game chosen under Your games through Steam, by its shortcut's number, and the open tab stays open. Without a chosen game, or with one
    that is not in Steam yet, it says what to do first and starts nothing."""
    _install(folders["home"])
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    opened = []
    window = _window(folders, open_url=lambda url: opened.append(url) or True)
    tabs, start = window.tabs, window.steam_tab.index
    assert start == 2 and tabs.tabText(start) == "Start in Steam" and "through Steam" in tabs.tabToolTip(start)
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
    what went wrong is said. While RPCS3 runs, no second one is started."""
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
    window.rpcs3_running = lambda: True
    window.table.selectRow(0)
    window.on_start_in_steam()
    assert window.running.text() == "RPCS3 is running: close it first, then start the game."
    window.close()


def test_start_game_starts_the_chosen_game_directly(qapp, folders):
    """Start game (owner, 29-11-2026, as PS5 KytyPS5 Manager's) runs the run wrapper with what the game's Steam
    shortcut passes, not through Steam, and waits until RPCS3 runs; a game need not be in Steam."""
    started: list[list[str]] = []
    window = _window(folders, game_start=started.append)
    tabs, start = window.tabs, window.start_tab.index
    assert start == 1 and tabs.tabText(start) == "Start game" and "without Steam" in tabs.tabToolTip(start)
    window.on_start_game()
    assert window.running.text() == "Choose a game under Your games first: Start game starts the chosen one."
    window.table.selectRow(0)
    window.on_start_game()
    assert window.running.text() == "Install RPCS3 first: Start game starts the game in it."
    _install(folders["home"])
    window.refresh()
    window.table.selectRow(0)
    game = window.chosen()
    window.rpcs3_running = lambda: bool(started)
    window.on_start_game()
    _wait(window, qapp)
    assert started == [[str(folders["run"]), "--no-gui", "--fullscreen", str(game.eboot)]]
    assert shortcuts.launch_options(game) == f'--no-gui --fullscreen "{game.eboot}"'     # as the shortcut
    assert window.running.text() == f"{game.title} runs, started directly."
    window.on_start_game()
    assert window.running.text() == "RPCS3 is running: close it first, then start the game."
    assert len(started) == 1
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
    import rpcs3_manager.main_window as module
    signed = [False]
    monkeypatch.setattr(module.steam, "signed_in", lambda folder: signed[0])
    window = _window(folders)
    assert window.steam_state.colour() == style.BAD and window.steam_state.kind == "bad"
    assert window.steam_state.toolTip() == "Steam not signed in\n" + module.STEAM_OFF
    assert window.pill.name == "RPCS3" and window.controller.name == "Controller"
    signed[0] = True
    window.show_steam()
    assert window.steam_state.kind == "ok" and window.steam_state.toolTip() == "Steam signed in\n" + module.STEAM_ON
    window.close()


def test_exit_rpcs3_is_on_while_rpcs3_runs_and_ends_it_at_once(qapp, folders):
    """Exit RPCS3 (owner, 22-11-2026): the first button of the row under Your games, on only while RPCS3 runs; a
    click ends it with no question and the line under the tabs says so."""
    runs = [True]
    ended: list[int] = []

    def end() -> list[int]:
        ended.append(1)
        runs[0] = False
        return [10]

    window = _window(folders, rpcs3_running=lambda: runs[0], rpcs3_end=end)
    row = window.exit_button.parentWidget().layout()
    buttons = next(row.itemAt(i).layout() for i in range(row.count())
                   if row.itemAt(i).layout() is not None and row.itemAt(i).layout().indexOf(window.exit_button) >= 0)
    assert buttons.indexOf(window.exit_button) + 1 == buttons.indexOf(window.rpcs3_button)
    assert window.exit_button.text() == "Exit RPCS3"
    assert "without saving" in window.exit_button.toolTip()
    assert window.exit_button.isEnabled()
    window.exit_button.click()
    assert ended == [1]
    assert window.running.text() == "RPCS3 was ended."
    assert not window.exit_button.isEnabled()
    window.rpcs3_end = lambda: []
    window.on_exit_rpcs3()
    assert window.running.text() == "RPCS3 was not running."
    window.close()


def test_rpcs3_running_and_end_read_proc(tmp_path):
    """RPCS3's process is found by its name, and ending it ends what it started first."""
    proc = tmp_path / "proc"
    for pid, comm, state, parent in ((10, "rpcs3", "S", 1), (20, "child", "S", 10), (30, "bash", "S", 1)):
        (proc / str(pid)).mkdir(parents=True)
        (proc / str(pid) / "comm").write_text(comm + "\n")
        (proc / str(pid) / "stat").write_text(f"{pid} ({comm}) {state} {parent} 0\n")
    assert userdata.rpcs3_running(proc)
    sent: list[int] = []
    assert processes.end(processes.find(userdata.is_rpcs3, proc), proc, kill=lambda pid, sig: sent.append(pid))
    assert sent == [20, 10]
    (proc / "10" / "stat").write_text(f"10 ({"rpcs3"}) Z 1 0\n")
    assert not userdata.rpcs3_running(proc)


def test_view_logs_shows_the_emulators_log_too(qapp, folders):
    """View logs (owner, 26-11-2026): two radio buttons above the log choose the app's log or what RPCS3 printed
    (emulator.log beside it, which the run wrapper writes). The hint names the file shown. A line the app logs
    shows only while its own log is shown. Clear logs empties the log shown, with its older ones."""
    from rpcs3_manager import APP_NAME
    log = folders["log_path"]
    log.write_text("26-11-2026 10:00:00 INFO the app's line\n")
    emulator_log = log.with_name("emulator.log")
    emulator_log.write_text("26-11-2026 10:00:01 INFO RPCS3 started: ~/game\nprinted\n")
    older = log.with_name("emulator.log.1")
    older.write_text("old\n")
    window = _window(folders)
    page = window.log_page
    assert page.app_button.text() == APP_NAME and page.emulator_button.text() == "RPCS3"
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
