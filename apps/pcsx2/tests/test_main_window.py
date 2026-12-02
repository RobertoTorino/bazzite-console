# SPDX-License-Identifier: GPL-3.0-or-later
"""The window on folders made in a temp folder: the states before and after installing, the BIOS chosen and
removed, the games in the table, the game folders, the plan for Steam, installing through the worker, Steam's
shortcuts changed with a fake "close Steam", PCSX2's settings kept at what the app owns, PCSX2's titles, each
game's screen, the tabs, the log with PCSX2's last run, the action pills and the blue look."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import pytest
from PyQt6.QtCore import QProcess, Qt
from PyQt6.QtWidgets import QLabel, QMessageBox

from conftest import make_bios, make_disc

from bazzite_console_core import processes, steam
from pcsx2_manager import library, LOGO_PATH, catalogue, emulator, memcards, pcsx2_settings, shortcuts, style
from pcsx2_manager.games import Game
from pcsx2_manager import main_window as window_module
from pcsx2_manager.main_window import MainWindow
from pcsx2_manager.userdata import bios_dir


@pytest.fixture
def folders(tmp_path):
    pcsx2 = tmp_path / "PCSX2"
    pcsx2.mkdir()
    make_disc(tmp_path / "Games" / "PS2" / "Two.iso", "SLUS_000.02")       # the app's own folder
    config = tmp_path / "Steam" / "userdata" / "1000" / "config"
    config.mkdir(parents=True)
    run = tmp_path / "bin" / "ps5-pcsx2-run"
    run.parent.mkdir()
    run.write_text("#!/bin/sh\n")
    return {"home": tmp_path / "emulator", "pcsx2_home": pcsx2, "steam_dir": tmp_path / "Steam", "run": run,
            "log_path": tmp_path / "app.log", "user_home": tmp_path, "drives": lambda: []}


@pytest.fixture(autouse=True)
def pinned_size(monkeypatch):
    """The AppImage install() writes (empty) is the pinned release's size."""
    monkeypatch.setattr(emulator, "SIZE", 0)


def _install(home: Path) -> None:
    (home / emulator.VERSION).mkdir(parents=True)
    (home / emulator.VERSION / emulator.MEMBER).write_text("")
    (home / "current").symlink_to(emulator.VERSION)


def _wait(window, qapp) -> None:
    deadline = time.monotonic() + 10
    while window.worker.running and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    qapp.processEvents()


def _window(folders, **kwargs) -> MainWindow:
    closed = kwargs.pop("closed", [])
    kwargs.setdefault("newer_release", lambda: None)                         # never GitHub in a test
    kwargs.setdefault("pcsx2_running", lambda: False)
    kwargs.setdefault("game_start", lambda command: None)                   # Start game: never a real PCSX2
    # Start in Steam: Steam takes the address at once and the game runs (never the real Steam in a test)
    kwargs.setdefault("steam_play", lambda url, open_url, started: steam.play(
        url, open_url, lambda: True, ready=lambda: True, sleep=lambda seconds: None))
    return MainWindow(**folders, steam_closed=lambda change: (closed.append(1), change())[0] and False,
                      steam_running=lambda: False, **kwargs)


def test_before_installing(qapp, folders):
    window = _window(folders)
    assert window.pill.text() == "Not installed"
    # The state alone, in the words every manager uses (owner, 07-11-2026); what Install does in the tip.
    assert window.emulator_state.text() == "Not installed. Install it with the Install button." and window.bios_state.text() == "Not installed."
    assert f"Install downloads PCSX2 {emulator.VERSION}" in window.emulator_state.toolTip()
    assert window.install_pill.isEnabled() and not window.remove_pill.isEnabled()
    assert not window.bios_remove_pill.isEnabled()                               # no dump to remove
    assert window.refresh_pill.isEnabled()
    assert window.table.rowCount() == 1                                          # the game in Games/PS2
    for name in ("bios_pill", "folder_pill", "forget_pill"):
        assert not hasattr(window, name), name                               # gone (owner, 03-11-2026): fixed folders
    assert [window.tabs.tabText(i) for i in range(window.tabs.count())] == ["Your games", "Start game",
                                                                             "Start in Steam", "Memory cards",
                                                                             "View logs", "Clear logs"]
    # The owner's order (20-11-2026), as PS5 shadPS4 Manager's: the version, Install, Uninstall and Refresh in the
    # header, the games' pills, Available in Steam and Play time under it. The Your games box went.
    assert [b.caption.text() for b in window.header_pills] == ["PCSX2 version", "Install", "Uninstall",
                                                               "Click to refresh"]
    assert [b.caption.text() for b in window.second_row] == ["Uninstall", "Available in Steam", "Uninstall", "Play time"]
    assert not hasattr(window, "games_box") and not hasattr(window, "remove_game_button")
    # Two columns under the pills: the states, each name with a colon, and the installed version beside them
    names = [w.text() for w in window.centralWidget().findChildren(QLabel)
             if w.text().endswith(":") and w.styleSheet() == "font-weight:700;"
             and not window.tabs.isAncestorOf(w)]                    # not the Memory cards tab's own labels
    assert names == ["PCSX2:", "BIOS:", "Game folder:", "Installed version:", "Recording:",
                     "Screenshot:"]
    assert window.version_state.text() == "—"
    for name in ("play_button", "memcards_button", "nightly_check", "refresh_button",
                 "install_button", "bios_button", "folder_button"):
        assert not hasattr(window, name), name                               # gone (owner, 24-10-2026)
    # The action pills (owner, 24-10-2026): what it is for in large type, what the pill does under it, the header
    # pills' size and all one width.
    assert [(p.value.text(), p.caption.text()) for p in window.actions] == [
        ("Games", "Uninstall"), ("BIOS", "Uninstall")]
    assert [(p.value.text(), p.caption.text()) for p in window.header_pills[1:3]] == [
        ("PCSX2", "Install"), ("PCSX2", "Uninstall")]
    assert all(p.sizeHint().height() == window.refresh_pill.sizeHint().height() for p in window.actions)
    window.show()                                       # spread over the width: all one width, no gap at the end
    window.centralWidget().layout().activate()
    assert len({p.width() for p in window.second_row}) <= 2            # equal but for a pixel of rounding
    assert abs(window.tabs.tabBar().tabRect(0).height() - window.install_pill.height()) <= 2   # tabs as big
    assert window.time_box.geometry().right() >= window.tabs.geometry().right() - 1    # Play time, the row's last
    assert len({p.width() for p in window.header_pills}) <= 2       # the header's pills spread the same way
    assert window.refresh_pill.geometry().right() >= window.tabs.geometry().right() - 1
    window.place_states()                               # the states end at the middle of the last pill (owner)
    window.centralWidget().layout().activate()
    centre = window.refresh_pill.mapTo(window, window.refresh_pill.rect().center()).x()
    right = window.steam_state.mapTo(window, window.steam_state.rect().topRight()).x()   # Steam last
    assert abs(right - centre) <= 8 and window.pill.x() < window.controller.x() < window.steam_state.x()
    assert "folders deep" not in window.folders_state.text()        # owner, 24-10-2026: the line went
    assert "PCSX2's release notes" in window.intro.text() and emulator.RELEASE_PAGE in window.intro.text()
    assert ">Wiki</a>" in window.intro.text() and "Manual" not in window.intro.text()
    window.close()


def test_installed_with_bios_and_games(qapp, folders, tmp_path):
    _install(folders["home"])
    window = _window(folders)
    assert window.pill.text() == "No BIOS" and not hasattr(window, "bios_box")       # the BIOS line says which
    assert "pcsx2.net" in window.bios_info.text_ and window.bios_state.text() == "Not installed."
    make_bios(bios_dir(folders["pcsx2_home"]))
    window.refresh()
    assert window.pill.text() == "Ready"
    assert "SCPH-70012.bin" in window.bios_state.text()
    assert str(bios_dir(folders["pcsx2_home"])) not in window.bios_state.text()    # the name, not the path
    assert str(bios_dir(folders["pcsx2_home"])) in window.bios_state.toolTip()
    assert window.emulator_box.value.text() == emulator.VERSION
    assert window.emulator_state.text() == "Installed. Uninstall with the Uninstall button."
    assert window.emulator_state.toolTip() == (f"PCSX2 {emulator.VERSION}, the nightly this version of the app "
                                               "was made with")
    assert window.table.rowCount() == 1 and window.steam_box.value.text() == "0"
    assert not window.install_pill.isEnabled() and window.remove_pill.isEnabled()
    assert window.bios_remove_pill.isEnabled()
    head = window.table.horizontalHeader().model()
    assert [head.headerData(c, Qt.Orientation.Horizontal) for c in range(6)] == [
        "In Steam", "Game title", "ID", "Type", "File name", "Screen setting"]        # owner, 24-10-2026
    assert window.table.item(0, 2).text() == "SLUS-00002"
    assert window.table.item(0, 4).text() == "Two.iso"                          # the file's name; the path as tip
    assert window.table.item(0, 4).toolTip() == str(tmp_path / "Games" / "PS2" / "Two.iso")
    assert not window.steam_button.isEnabled()                                  # nothing to change
    window.close()


def test_the_controller_state(qapp, folders, tmp_path):
    """Beside the title: whether a controller is connected, from the kernel's list, looked at again every few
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
    devices.unlink()
    window.show_controller()
    assert window.controller.text() == "No controller"
    window.close()
    assert not window.controller_timer.isActive()


def test_the_play_time_in_the_header(qapp, folders, tmp_path):
    """The time spent in all games together, as PCSX2 counts it in playtime.dat, with each game in the tip; a dash
    while there is none."""
    _install(folders["home"])
    window = _window(folders)
    assert window.time_box.value.text() == "—" and "none yet" in window.time_box.toolTip()
    (folders["pcsx2_home"] / "inis").mkdir(exist_ok=True)
    (folders["pcsx2_home"] / "inis" / "playtime.dat").write_text(
        f"{'SLUS-00002':<32} {'1482':<20} {'1792814410':<20}\n{'SLUS-99999':<32} {'2400':<20} {'1792814849':<20}\n"
        f"{'SLUS-00000':<32} {'0':<20} {'0':<20}\nbroken line\n")
    window.refresh()
    assert window.time_box.value.text() == "1 h 4 min"
    tip = window.time_box.toolTip().splitlines()
    assert tip[1].startswith("SLUS-99999: 40 min, last played ") and tip[2].startswith("Two: 24 min 42 s, last ")
    assert len(tip) == 3                                                        # a game never played is left out
    window.close()


def test_pcsx2_updated_itself(qapp, folders):
    _install(folders["home"])
    emulator.appimage(folders["home"]).write_bytes(b"another build")
    window = _window(folders)
    assert window.emulator_state.text() == "Installed. Uninstall with the Uninstall button."
    assert "updated itself" in window.emulator_state.toolTip() and window.emulator_box.value.text() == "other"
    assert window.install_pill.isEnabled()                                      # puts the pinned release back
    window.close()


def test_the_bios_is_taken_from_the_apps_folder(qapp, folders, tmp_path, monkeypatch):
    """The dump put in Games/PS2/BIOS is copied into PCSX2's bios folder with the files beside it, once PCSX2 is
    installed and while it does not run (owner, 03-11-2026), and PCSX2 uses it; an unchanged folder copies nothing
    again. Remove takes a dump out of PCSX2's folder and of Games/PS2/BIOS, with its files."""
    monkeypatch.setenv("HOME", str(tmp_path))
    _install(folders["home"])
    dumps = library.bios_home(tmp_path)
    make_bios(dumps, "SCPH10000.BIN")
    (dumps / "SCPH10000.MEC").write_bytes(b"\0" * 4)
    (dumps / "other.txt").write_text("not the dump's")
    running = [True]
    window = _window(folders, pcsx2_running=lambda: running[0])
    assert not bios_dir(folders["pcsx2_home"]).exists() and window.pill.text() == "No BIOS"
    assert "in ~/Games/PS2/BIOS: the app copies it into PCSX2." in window.bios_info.text_
    running[0] = False
    window.refresh()
    folder = bios_dir(folders["pcsx2_home"])
    assert sorted(p.name for p in folder.iterdir()) == ["SCPH10000.BIN", "SCPH10000.MEC", "SCPH10000.nvm"]
    assert pcsx2_settings.chosen_bios(folders["pcsx2_home"]) == "SCPH10000.BIN"
    assert ("BIOS taken from ~/Games/PS2/BIOS into PCSX2: SCPH10000.BIN, SCPH10000.MEC, SCPH10000.nvm."
            in window.output.toPlainText())
    assert window.bios_state.text() == "<b>SCPH10000.BIN</b>" and window.pill.text() == "Ready"
    said = window.output.toPlainText().count("BIOS taken from")
    window.refresh()
    assert window.output.toPlainText().count("BIOS taken from") == said         # unchanged: nothing copied again
    second = make_bios(folder, "SCPH-70004.BIN")                                # one put in PCSX2's folder by hand
    window.refresh()
    assert "also there: SCPH-70004.BIN" in window.bios_state.toolTip() and "also" not in window.bios_state.text()
    running[0] = True
    window.remove_bios(second)
    assert window.running.text() == window_module.RUNNING and second.is_file()
    running[0] = False
    window.remove_bios(second)
    assert sorted(p.name for p in folder.iterdir()) == ["SCPH10000.BIN", "SCPH10000.MEC", "SCPH10000.nvm"]
    assert window.running.text() == ("SCPH-70004.BIN, SCPH-70004.nvm removed from PCSX2's BIOS folder. "
                                     "PCSX2 uses SCPH10000.BIN now.")
    window.remove_bios(folder / "SCPH10000.BIN")
    assert list(folder.iterdir()) == [] and window.running.text().endswith("PCSX2 has no BIOS now.")
    assert sorted(p.name for p in dumps.iterdir()) == ["other.txt"]             # the copy in Games/PS2/BIOS went too
    assert window.pill.text() == "No BIOS" and not window.bios_remove_pill.isEnabled()
    window.close()


def test_pcsx2_is_set_up_once_installed(qapp, folders, tmp_path):
    """Before PCSX2 is installed nothing is written; then its settings get what the app owns, and a game starts
    straight away. While PCSX2 runs they are left alone."""
    ini = pcsx2_settings.settings_path(folders["pcsx2_home"])
    window = _window(folders)
    assert not ini.exists()
    window.close()
    _install(folders["home"])
    running = [True]
    window = _window(folders, pcsx2_running=lambda: running[0])
    assert not ini.exists()
    running[0] = False
    window.refresh()
    text = ini.read_text()
    assert "SetupWizardIncomplete = false" in text and "Cross = SDL-0/FaceSouth" in text
    assert "HideMouseCursor = true" in text                                     # the mouse hidden in a game
    assert "ShutdownVM = SDL-0/Back & SDL-0/Start" in text                      # Select + Start quits, by default
    assert "PCSX2 set up: PCSX2's settings made from its own defaults" in window.output.toPlainText()
    window.close()


def test_pcsx2s_titles_name_the_games(qapp, folders, tmp_path):
    """With PCSX2's catalog beside the AppImage, a game is named as PCSX2 names it, in the table and in Steam; a
    game PCSX2 does not know keeps its file's name, without the serial in it."""
    _install(folders["home"])
    current = emulator.appimage(folders["home"]).parent
    (current / catalogue.GAME_INDEX).write_text('SLUS-00002:\n  name: "Two Of Them"\n  region: "NTSC-U"\n')
    (current / catalogue.PATCHES).write_bytes(_patches({}))
    make_disc(tmp_path / "Games" / "PS2" / "SLUS_000.07.Seven.iso", "SLUS_000.07")
    window = _window(folders)
    titles = [window.table.item(r, 1).text() for r in range(window.table.rowCount())]
    assert titles == ["Seven", "Two Of Them"]
    assert sorted(shortcuts.names(window.games).values()) == ["[PS2] Seven", "[PS2] Two Of Them"]
    window.close()


def _patches(files: dict[str, str]) -> bytes:
    import io
    import zipfile
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, text in files.items():
            archive.writestr(name, text)
    return out.getvalue()


def test_each_games_screen(qapp, folders, tmp_path):
    """The Screen column: Widescreen only for a game PCSX2 has a widescreen patch for, the choice kept in the game's
    own settings in PCSX2; a compressed image has no choice; nothing is written while PCSX2 runs."""
    from pcsx2_manager.games import elf_crc
    _install(folders["home"])
    program = b"\x7fELF" + bytes(range(60))
    crc = elf_crc(program)
    make_disc(tmp_path / "Games" / "PS2" / "Wide.iso", "SLUS_000.08", program=program)
    make_disc(tmp_path / "Games" / "PS2" / "Two.iso", "SLUS_000.02", program=b"\x7fELF two")    # no patch for this one
    (tmp_path / "Games" / "PS2" / "Packed.chd").write_bytes(b"MComprHD")
    current = emulator.appimage(folders["home"]).parent
    (current / catalogue.GAME_INDEX).write_text("")
    (current / catalogue.PATCHES).write_bytes(_patches({f"SLUS-00008_{crc:08X}.pnach": "[Widescreen 16:9]\n"}))
    running = [False]
    window = _window(folders, pcsx2_running=lambda: running[0])
    rows = {window.table.item(r, 1).text(): r for r in range(window.table.rowCount())}
    wide, two, packed = (window.table.cellWidget(rows[t], 5) for t in ("Wide", "Two", "Packed"))
    assert [wide.itemText(i) for i in range(wide.count())] == ["Original", "Widescreen", "Fill screen"]
    assert [two.itemText(i) for i in range(two.count())] == ["Original", "Fill screen"]   # PCSX2 has no patch
    assert not packed.isEnabled()
    wide.setCurrentIndex(wide.findData(pcsx2_settings.WIDESCREEN))
    path = pcsx2_settings.game_settings(folders["pcsx2_home"], "SLUS-00008", crc)
    assert path.name == f"SLUS-00008_{crc:08X}.ini" and "EnableWideScreenPatches = true" in path.read_text()
    assert window.running.text() == "Wide: widescreen."
    running[0] = True
    wide = window.table.cellWidget(rows["Wide"], 5)
    wide.setCurrentIndex(wide.findData(pcsx2_settings.FILL))
    assert window.running.text() == window_module.RUNNING
    assert pcsx2_settings.read_screen(path) == pcsx2_settings.WIDESCREEN                     # unchanged
    assert window.table.cellWidget(rows["Wide"], 5).currentData() == pcsx2_settings.WIDESCREEN
    window.close()


def test_the_apps_own_game_folders(qapp, folders, tmp_path, monkeypatch):
    """The games are put in Games/PS2 in the home folder, made with its BIOS folder when the app opens, and in
    Games/PS2 on a removable drive that has one (owner, 03-11-2026: fixed folders, no folder choosing); no folder is
    chosen or remembered any more."""
    monkeypatch.setenv("HOME", str(tmp_path))
    _install(folders["home"])
    make_disc(tmp_path / "sd" / "Games" / "PS2" / "Deep" / "One.iso", "SLUS_000.01")
    (tmp_path / "stick").mkdir()                                                # a drive without the folder
    window = _window({**folders, "drives": lambda: [tmp_path / "sd", tmp_path / "stick", tmp_path / "gone"]})
    assert window.folders == [tmp_path / "Games" / "PS2", tmp_path / "sd" / "Games" / "PS2"]
    assert (tmp_path / "Games" / "PS2" / "BIOS").is_dir()                      # made for the dump
    assert [window.table.item(r, 1).text() for r in range(2)] == ["One", "Two"]
    assert window.table.rowCount() == 2
    text = window.folders_state.text()
    assert text == "<b>~/Games/PS2</b>, <b>~/sd/Games/PS2</b>"                 # what goes there: the info symbol
    assert window.folders_info.text_ == ("Drop your games in ~/Games/PS2, .ISO, .CHD, .CSO, .ZSO or .GZ. Drop your "
                                         "own BIOS in ~/Games/PS2/BIOS. A USB drive or an SD card with a Games/PS2 "
                                         "folder is also checked for content.")
    assert str(tmp_path) not in text and window.folders_state.toolTip() == "~/Games/PS2\n~/sd/Games/PS2"
    assert "folders" not in window.settings.DEFAULTS
    window.close()


def test_a_compressed_image_is_marked(qapp, folders, tmp_path):
    _install(folders["home"])
    (tmp_path / "Games" / "PS2" / "Lumines.chd").write_bytes(b"MComprHD")
    window = _window(folders)
    row = [window.table.item(r, 1).text() for r in range(window.table.rowCount())].index("Lumines")
    assert window.table.item(row, 3).text() == "CHD" and "not looked into" in window.table.item(row, 3).toolTip()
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
    assert window.running.text() == f"PCSX2 {emulator.VERSION} is installed."
    assert window.version == emulator.VERSION and window.pill.text() == "No BIOS"
    assert window.refresh_pill.isEnabled()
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
    assert "c62828" in window.running.styleSheet()
    assert window.install_pill.isEnabled() and not window.worker.running
    window.close()


def test_steam_added_and_taken_out(qapp, folders, monkeypatch, tmp_path):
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
    assert list(shortcuts.in_steam(folders["steam_dir"]).values()) == ["[PS2] Two"]
    assert window.steam_box.value.text() == "1" and window.table.item(0, 0).checkState() == Qt.CheckState.Checked
    assert window.table.item(0, 0).toolTip() == "In Steam"
    window.table.item(0, 0).setCheckState(Qt.CheckState.Unchecked)
    add, remove = window.steam_plan()
    assert add == [] and [g.title for g in remove] == ["Two"]
    window.on_update_steam()
    _wait(window, qapp)
    assert shortcuts.in_steam(folders["steam_dir"]) == {} and "1 taken out" in window.running.text()
    window.close()


def test_update_steam_reads_the_file_back(qapp, folders, monkeypatch, tmp_path):
    """Right after the write, while Steam is closed, Steam's file is read back (owner, 03-11-2026): a game written
    but not found is named on the status line, and a file that cannot be read back is said."""
    _install(folders["home"])
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    real = shortcuts.in_steam
    answers: list = []
    window = _window(folders)
    window.table.item(0, 0).setCheckState(Qt.CheckState.Checked)
    monkeypatch.setattr(shortcuts, "in_steam", lambda folder: answers.pop() if answers else real(folder))
    answers.append({})                                          # what the read-back finds; refresh reads for real
    window.on_update_steam()
    _wait(window, qapp)
    assert "Read back from Steam's file, 0 of the 1 game(s) are there: not Two." in window.running.text()
    assert list(real(folders["steam_dir"]).values()) == ["[PS2] Two"]                  # written all the same
    def broken(folder):
        raise OSError("unreadable")
    window.table.item(0, 0).setCheckState(Qt.CheckState.Unchecked)
    monkeypatch.setattr(shortcuts, "in_steam", lambda folder: broken(folder) if answers and answers.pop() else real(folder))
    answers.append(True)
    window.on_update_steam()
    _wait(window, qapp)
    assert "Steam's file could not be read back: unreadable" in window.running.text()
    window.close()


def test_a_shortcut_named_before_the_system_prefix_is_renamed(qapp, folders, monkeypatch, tmp_path):
    """A shortcut named by the title alone, as before "[PS2] ": Update Steam is on for it and renames it, with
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
    assert item["AppName"] == f"[PS2] {game.title}" and item["LastPlayTime"] == 1750000000
    assert not list((config / "grid").glob(f"{old.number}*")) and not window.steam_button.isEnabled()
    window.close()


def test_a_shortcut_of_a_game_no_longer_found_is_taken_out(qapp, folders):
    _install(folders["home"])
    gone = Game(Path("/old/games/gone.iso"), "Gone")
    steam.write_shortcuts(folders["steam_dir"], shortcuts.changes([gone], [], folders["run"], Path("/i.png"), {},
                                                                  art=False))
    window = _window(folders)
    add, remove = window.steam_plan()
    assert add == [] and [(str(g.file), g.title) for g in remove] == [(str(gone.file), "[PS2] Gone")]
    assert window.steam_button.isEnabled()
    window.close()


def test_no_steam_game_mode_or_no_wrapper(qapp, folders, monkeypatch, tmp_path):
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
    assert "install PS5 PCSX2 Manager through the portal first" in window.running.text()
    assert not window.worker.running
    window.close()


def test_the_blue_look(qapp, folders):
    _install(folders["home"])
    window = _window(folders)
    from bazzite_console_core.theme import OUTLINE
    assert style.BLUE in window.styleSheet()
    assert window.covers_button.property("primary") is None and window.steam_button.property("primary")
    assert style.BLUE in window.emulator_box.styleSheet() and style.BLUE in window.refresh_pill.styleSheet()
    for pill in (*window.header_pills, *window.actions):
        sheet = pill.styleSheet()                       # the blue left edge only, also under the mouse (owner)
        assert sheet.rfind(f"border-left-color:{style.BLUE}") > sheet.rfind(OUTLINE) >= 0, pill.caption.text()
        assert style.HOVER_SHEEN in sheet and style.BLUE_TINT not in sheet
    assert all(p.value.styleSheet() == window.refresh_pill.value.styleSheet() for p in window.actions)  # same type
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


def test_a_newer_pcsx2_is_mentioned(qapp, folders):
    from bazzite_console_core.updates import ReleaseInfo
    _install(folders["home"])
    release = ReleaseInfo("2.9.0", "v2.9.0", "https://github.com/PCSX2/pcsx2/releases/tag/v2.9.0", "2026-11-30")
    window = _window(folders, newer_release=lambda: release)
    deadline = time.monotonic() + 10
    while window.newer is None and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    tip = window.emulator_state.toolTip()                   # the line stays the state; the tip and the log say
    assert window.emulator_state.text() == "Installed. Uninstall with the Uninstall button."
    assert "PCSX2 2.9.0 is out (2026-11-30)" in tip and "releases/tag/v2.9.0" in tip
    assert "PCSX2 2.9.0 is out (2026-11-30)" in window.output.toPlainText()
    assert window.install_pill.isEnabled() is False                                # it never installs that one
    from bazzite_console_core import upstream
    assert upstream.read_all() == {}                    # the release is pinned: the portal has nothing to announce
    window.close()


def test_the_log_tab(qapp, folders, tmp_path):
    """What the window says goes to the Log tab with the time, after what the log file held already."""
    folders["log_path"].write_text("23-10-2026 22:14:00 INFO PS5 PCSX2 Manager 0.9.1 started\n")
    _install(folders["home"])
    window = _window(folders)
    lines = window.output.toPlainText().splitlines()
    assert lines[0] == "23-10-2026 22:14:00 INFO PS5 PCSX2 Manager 0.9.1 started"
    assert lines[1].endswith(" INFO PCSX2 set up: PCSX2's settings made from its own defaults, its own updates off, "
                             "the mouse pointer hidden in a game, player 1 on the first controller, Select + Start "
                             "quits a game.")
    assert lines[1][:19].count("-") == 2 and lines[1][10] == " "                 # DD-MM-YYYY HH:MM:SS
    window.say("Steam was not changed: no Steam", ok=False)
    lines = window.output.toPlainText().splitlines()
    assert lines[-1].endswith(" ERROR Steam was not changed: no Steam") and "c62828" in window.running.styleSheet()
    assert str(folders["log_path"]) in window.tabs.widget(4).findChildren(QLabel)[0].text()
    window.close()


def test_clear_logs_empties_the_log(qapp, folders):
    """Clear logs, the tab beside Log that is a button (owner, 18-11-2026): the log file emptied, the older ones
    beside it removed and the Log tab emptied with them, the open page kept."""
    log = folders["log_path"]
    log.write_text("18-11-2026 10:00:00 INFO PS5 PCSX2 Manager started\n")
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
    assert window.time_box.caption.text() == "Play time" and window.time_box.y() == window.bios_remove_pill.y()
    assert window.time_box.x() > window.bios_remove_pill.x() and abs(window.time_box.width()
                                                                     - window.second_row[0].width()) <= 1
    assert bar.count() == 6 and len({bar.tabRect(i).width() for i in range(6)}) <= 2    # equal but for a pixel
    assert not bar.drawBase()
    assert bar.tabRect(0).left() <= 1 and abs(bar.tabRect(5).right() - (window.tabs.width() - 1)) <= 1
    assert re.sub(r"<[^>]+>", "", window.intro.text()) == "PCSX2's release notes · Wiki"
    assert window.intro.styleSheet() == window.refresh_pill.caption.styleSheet() == style.CAPTION
    assert f"href='{emulator.RELEASE_PAGE}'" in window.intro.text() and "text-decoration:none" in window.intro.text()
    assert style.BLUE not in window.intro.text() and window.intro.openExternalLinks()
    assert [label.text() for label in window.record_keys] == [
        "Recording:", "F8 = 30 fps. F9 = 60 fps. F10 = Stop.", "Screenshot:", "F11."]       # under Installed version
    assert all(label.isVisible() for label in window.record_keys)                   # a KDE desktop (conftest)
    window.close()


def test_the_steam_link(qapp, folders):
    """The info symbol under the games (owner, 18-11-2026, in place of the line of text): a click shows what the
    boxes, Screen setting and Start game do, and Steam in it is a link the app opens itself."""
    import re
    opened = []
    window = _window(folders, open_url=lambda url: opened.append(url) or True)
    window.show()
    window.steam_info.click()
    label = window.steam_info.popup.findChild(QLabel)
    assert re.sub(r"<[^>]+>", "", label.text()) == ("A checkmark before a game adds the game to Steam. Screen setting "
                                                    "sets how it fills the screen. When you click Start in Steam, the "
                                                    "game starts from Steam. Start game starts it directly, without "
                                                    "Steam.")
    assert ">Steam</a>" in label.text() and not label.openExternalLinks()
    label.linkActivated.emit("steam://open/games")
    assert opened == ["steam://open/games"] and "Steam was opened." in window.output.toPlainText()
    window.close()


def test_pcsx2s_window(qapp, folders, tmp_path, monkeypatch):
    """PCSX2 settings, left of Games Uninstall (Remove game… until 20-11-2026; owner, 18-11-2026, as PS5 PPSSPP Manager's): PCSX2's own window, through
    the run wrapper and without a game; off until PCSX2 is installed."""
    window = _window(folders)
    assert window.pcsx2_button.text() == "PCSX2 settings" and not window.pcsx2_button.isEnabled()
    window.close()
    _install(folders["home"])
    log = tmp_path / "args"
    folders["run"].write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n')
    folders["run"].chmod(0o755)
    window = _window(folders)
    window.show()
    qapp.processEvents()
    assert window.pcsx2_button.isEnabled() and window.pcsx2_button.x() < window.covers_button.x()
    window.pcsx2_button.click()
    deadline = time.monotonic() + 10
    while not log.exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert log.read_text().splitlines() == [""]
    assert window.output.toPlainText().splitlines()[-1].endswith(" INFO PCSX2's own window was opened.")
    window.close()
    # Run from a checkout, the wrapper is not in ~/.local/bin yet: the one in the app folder is started
    from pcsx2_manager import ROOT
    started = []
    monkeypatch.setattr(QProcess, "startDetached", lambda program, args: (started.append(program), (True, 1))[1])
    folders["run"].unlink()
    window = _window(folders)
    window.on_open_pcsx2()
    assert started == [str(ROOT / shortcuts.RUN_NAME)] and (ROOT / shortcuts.RUN_NAME).is_file()
    window.close()


EMULOG = """\
[    0.0733] PCSX2 v2.8.2
[    0.0799] SDLInputSource: Using Controller DB from resources.
[    0.5080]   Serial: SLUS-00002
[    0.5080]   CRC: 833FE0A4
[    1.0259] SDLInputSource: Opened gamepad 1 (instance id 1, player id 0): DualSense Edge Wireless Controller
[    1.8640] Enabled patch: Widescreen 16:9
[  352.6112] Add 346 seconds play time to SLUS-00002 -> now 346
[  352.7374] Releasing host memory for virtual systems...
"""


def test_pcsx2s_last_run_is_logged_once(qapp, folders, tmp_path):
    """PCSX2's own log of its last run (the game, the play time, the controller) goes into the app's log the next
    time the window looks, once per run; a run without a game is nothing to say."""
    import os
    _install(folders["home"])
    current = emulator.appimage(folders["home"]).parent
    (current / catalogue.GAME_INDEX).write_text('SLUS-00002:\n  name: "Two Of Them"\n')
    emulog = folders["pcsx2_home"] / "logs" / "emulog.txt"
    emulog.parent.mkdir()
    emulog.write_text(EMULOG)
    os.utime(emulog, (1792814849, 1792814849))
    window = _window(folders)
    until = time.strftime("%d-%m-%Y %H:%M:%S", time.localtime(1792814849))
    line = (f"Two Of Them (SLUS-00002) was played for 5 min 46 s in PCSX2 2.8.2, until {until}, with the "
            "controller DualSense Edge Wireless Controller.")
    assert window.output.toPlainText().count(line) == 1
    assert "was played" not in window.running.text()                            # not the status line: it is past
    window.refresh()
    assert window.output.toPlainText().count(line) == 1                         # once
    emulog.write_text(EMULOG.replace("[  352.6112] Add 346 seconds play time to SLUS-00002 -> now 346\n", "")
                      .replace("Opened gamepad 1 (instance id 1, player id 0): DualSense Edge Wireless Controller",
                               "Using Controller DB from resources."))
    os.utime(emulog, (1792814900, 1792814900))                                  # another run, ended by Steam
    window.refresh()
    assert "was played for about 5 min 52 s in PCSX2 2.8.2, until" in window.output.toPlainText()
    assert window.output.toPlainText().endswith("without a controller.")
    emulog.write_text("[    0.0733] PCSX2 v2.8.2\n[    0.5000] Releasing host memory for virtual systems...\n")
    os.utime(emulog, (1792814950, 1792814950))
    window.refresh()
    assert window.output.toPlainText().count("was played") == 2                 # no game: nothing said
    window.close()


def test_the_tabs_follow_pcsx2s_folder(qapp, folders):
    """The Memory cards tab reads PCSX2's folder when the window refreshes, and nothing of its is written while
    PCSX2 runs."""
    _install(folders["home"])
    running = [False]
    window = _window(folders, pcsx2_running=lambda: running[0])
    (window.memcard_page.folder).mkdir(parents=True)
    from pcsx2_manager import memcards
    memcards.new_card(window.memcard_page.folder, "Mcd001.ps2", 8)
    window.refresh()
    assert window.memcard_page.card().name == "Mcd001.ps2"
    running[0] = True
    window.refresh()
    assert not window.memcard_page.slot_combo.isEnabled() and not window.memcard_page.warning.isHidden()
    window.close()


def test_covers_with_the_suites_key(qapp, folders, monkeypatch, tmp_path):
    """Steam artwork… keeps the suite's key; Update Steam then looks up the games and puts all four pictures in
    place of the drawn ones, and a game in Steam not looked up yet makes the button do something again."""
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
        if "/game/1?" in url:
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
    game = window.ticked()[0]
    assert window.no_cover == {str(game.file)} and window.steam_button.isEnabled()
    window.on_update_steam()
    _wait(window, qapp)
    assert window.running.text().startswith("Covers: SteamGridDB had pictures for 1 of 1 game(s).\n1 game(s) in")
    for endpoint in ("grids", "heroes", "logos"):                               # all four kinds
        assert any(f"{endpoint}/game/1?" in url for url in asked), endpoint
    assert "0123456789abcdef" not in window.output.toPlainText()
    number = shortcuts.entry(game, "[PS2] Two", folders["run"], LOGO_PATH)["appid"] & 0xFFFFFFFF
    grid = steam.user_folders(folders["steam_dir"])[0] / "grid"
    for suffix in ("p", "", "_hero", "_logo"):
        assert QImage(str(grid / f"{number}{suffix}.png")).pixelColor(10, 10).name() == "#0000ff", suffix
    assert window.no_cover == set() and not window.steam_button.isEnabled()
    window.close()


def test_bazzites_volume_for_pcsx2(qapp, folders, tmp_path):
    """The volume Bazzite remembers for PCSX2 (WirePlumber's stream-properties, core's sound): said once while PCSX2
    is muted there (owner, 24-10-2026, as PS5 RPCS3 Manager's), with Unmute under the games only then (owner,
    29-11-2026: the Settings tab went)."""
    from pcsx2_manager.main_window import SOUND_MUTED
    state = tmp_path / "state" / "wireplumber" / "stream-properties"
    state.parent.mkdir(parents=True)
    window = _window(folders, sound_state=state)
    assert window.unmute_button.isHidden() and window.sound is None
    state.write_text('[stream-properties]\nOutput/Audio:application.name:PCSX2={"volume":1.000000, "mute":true, '
                     '"channelVolumes":[1.000000, 1.000000], "channelMap":["FL", "FR"]}\n')
    window.refresh()
    assert not window.unmute_button.isHidden() and window.running.text() == SOUND_MUTED
    assert "Unmute under Your games" in SOUND_MUTED and "Settings" not in SOUND_MUTED
    window.say("something else")
    window.refresh()
    assert window.running.text() == "something else"                            # said once
    state.write_text('[stream-properties]\nOutput/Audio:application.name:PCSX2={"volume":0.700000, "mute":false}\n')
    window.refresh()
    assert window.unmute_button.isHidden()
    assert window.output.toPlainText().count("muted in Bazzite") == 1
    state.write_text('[stream-properties]\nOutput/Audio:application.name:PCSX2={"volume":0.000000, "mute":false}\n')
    window.refresh()
    assert window.unmute_button.isHidden() and "turned down to 0 %" in window.running.text()
    window.close()


def test_the_tabs_are_not_squeezed_under_the_introduction(qapp, folders):
    """The introduction's lines count in the window's minimum height (core's WrappedLabel; owner, 24-10-2026,
    from PS5 RPCS3 Manager), so the tabs below get their minimum."""
    window = _window(folders)
    window.tabs.setCurrentIndex(3)                      # Memory cards
    window.show()
    qapp.processEvents()
    assert window.intro.minimumHeight() == window.intro.heightForWidth(window.intro.width()) > 0
    assert window.tabs.height() >= window.tabs.minimumSizeHint().height()
    window.close()


def test_the_state_lines_links_take_a_click(qapp, folders):
    """The PCSX2 and BIOS lines hold links (the release notes, PCSX2's BIOS page): a state line takes a click on a
    link, not only a selection of its text (owner, 24-10-2026: found in PS5 shadPS4 Manager's window, built the same
    way, where a click on a link did nothing)."""
    window = _window(folders)
    for label in (window.emulator_state, window.bios_state, window.folders_state):
        assert label.textInteractionFlags() & Qt.TextInteractionFlag.LinksAccessibleByMouse
        assert label.textInteractionFlags() & Qt.TextInteractionFlag.TextSelectableByMouse
    window.close()


def test_unmute_bazzites_volume(qapp, folders, tmp_path):
    """Unmute beside PCSX2 settings (owner, 24-10-2026; under the games since 29-11-2026): shown while PCSX2 is muted
    there only; a click runs core's unmute off the window and the button follows what WirePlumber stored; a failure
    is said in red."""
    state = tmp_path / "state" / "wireplumber" / "stream-properties"
    state.parent.mkdir(parents=True)
    state.write_text('[stream-properties]\nOutput/Audio:application.name:PCSX2={"volume":1.000000, "mute":true}\n')
    window = _window(folders, sound_state=state)
    window.show()
    qapp.processEvents()
    assert window.unmute_button.isVisible() and window.unmute_button.text() == "Unmute"
    asked = []

    def unmute(name, path):
        asked.append((name, path))
        path.write_text('[stream-properties]\nOutput/Audio:application.name:PCSX2={"volume":1.000000, "mute":false}\n')
        return 1.0, False
    window.unmute = unmute
    window.unmute_button.click()
    deadline = time.monotonic() + 10
    while window.unmuting.running and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    qapp.processEvents()
    assert asked == [("PCSX2", state)]
    assert window.running.text() == "PCSX2's sound is on again in Bazzite's sound settings."
    assert not window.unmute_button.isVisible()

    def refused(name, path):
        from bazzite_console_core import sound
        raise sound.SoundError("pactl is not installed: Unmute needs PipeWire's PulseAudio tools (pactl and paplay).")
    state.write_text('[stream-properties]\nOutput/Audio:application.name:PCSX2={"volume":1.000000, "mute":true}\n')
    window.refresh()
    window.unmute = refused
    window.unmute_button.click()
    deadline = time.monotonic() + 10
    while window.unmuting.running and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    qapp.processEvents()
    assert window.running.text().startswith("pactl is not installed") and "c62828" in window.running.styleSheet()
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
    assert game.title == "Two" and window.remove_game_pill.isEnabled()
    target = tmp_path / "Games" / "PS2" / "Two.iso"
    assert target.exists()
    seen = []
    monkeypatch.setattr(KeepDialog, "exec", lambda self: (seen.append(self.items), QDialog.DialogCode.Rejected)[1])
    window.on_remove_game()
    assert [item.label for item in seen[0]] == ["Two.iso (the disc image)"] and target.exists()
    assert window.running.text() == "Nothing was deleted."

    def keep_it(self):
        self.items[0].delete = False
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(KeepDialog, "exec", keep_it)
    window.on_remove_game()
    _wait(window, qapp)
    assert target.exists() and window.running.text() == "Two: deleted nothing. Kept: Two.iso (the disc image)."
    window.table.selectRow(0)
    monkeypatch.setattr(KeepDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    window.on_remove_game()
    _wait(window, qapp)
    assert not target.exists() and window.running.text() == "Two: deleted Two.iso (the disc image)."
    assert "Two" not in [window.table.item(r, 1).text() for r in range(window.table.rowCount())]
    window.close()


def test_start_game_starts_the_chosen_game_directly(qapp, folders):
    """Start game (owner, 29-11-2026, as PS5 KytyPS5 Manager's) runs the run wrapper with the arguments of the
    game's shortcut, not through Steam, and waits until PCSX2 runs; a game need not be in Steam."""
    started: list[list] = []
    window = _window(folders, game_start=started.append)
    tabs, start = window.tabs, window.start_tab.index
    assert start == 1 and tabs.tabText(start) == "Start game" and "without Steam" in tabs.tabToolTip(start)
    window.table.clearSelection()
    window.on_start_game()
    assert window.running.text() == "Choose a game under Your games first: Start game starts the chosen one."
    window.table.selectRow(0)
    window.on_start_game()
    assert window.running.text() == "Install PCSX2 first: Start game starts the game in it."
    _install(folders["home"])
    window.refresh()
    window.table.selectRow(0)
    game = window.chosen()
    window.pcsx2_running = lambda: bool(started)
    tabs.tabBarClicked.emit(start)
    _wait(window, qapp)
    assert started == [[folders["run"], "-nogui", "-fullscreen", "--", str(game.file)]]
    assert shortcuts.launch_options(game) == f'-nogui -fullscreen -- "{game.file}"'      # as its shortcut
    assert window.running.text() == f"{game.title} runs, started directly."
    window.table.selectRow(0)
    window.on_start_game()
    assert window.running.text() == "PCSX2 is running: close it first, then start the game."
    assert len(started) == 1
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
    what went wrong is said. While PCSX2 runs, no second one is started."""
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
    window.pcsx2_running = lambda: True
    window.table.selectRow(0)
    window.on_start_in_steam()
    assert window.running.text() == "PCSX2 is running: close it first, then start the game."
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
    """Steam beside the title (owner, 22-11-2026): a green dot while Steam runs and is signed in, a red one
    otherwise, looked at again with the controller."""
    import pcsx2_manager.main_window as module
    signed = [False]
    monkeypatch.setattr(module.steam, "signed_in", lambda folder: signed[0])
    window = _window(folders)
    assert window.steam_state.shown() == "Steam" and window.steam_state.kind == "bad"
    assert window.steam_state.toolTip() == "Steam not signed in\n" + module.STEAM_OFF
    assert window.pill.shown() == "Installed" and window.controller.shown() == "Controller"
    signed[0] = True
    window.show_steam()
    assert window.steam_state.kind == "ok" and window.steam_state.toolTip() == "Steam signed in\n" + module.STEAM_ON
    window.close()


def test_exit_pcsx2_is_on_while_pcsx2_runs_and_ends_it_at_once(qapp, folders):
    """Exit PCSX2 (owner, 22-11-2026): the first button of the row under Your games, on only while PCSX2 runs; a
    click ends it with no question and the line under the tabs says so."""
    runs = [True]
    ended: list[int] = []

    def end() -> list[int]:
        ended.append(1)
        runs[0] = False
        return [10]

    window = _window(folders, pcsx2_running=lambda: runs[0], pcsx2_end=end)
    row = window.exit_button.parentWidget().layout()
    buttons = next(row.itemAt(i).layout() for i in range(row.count())
                   if row.itemAt(i).layout() is not None and row.itemAt(i).layout().indexOf(window.exit_button) >= 0)
    assert buttons.indexOf(window.exit_button) + 1 == buttons.indexOf(window.pcsx2_button)
    assert window.exit_button.text() == "Exit PCSX2"
    assert "without saving" in window.exit_button.toolTip()
    assert window.exit_button.isEnabled()
    window.exit_button.click()
    assert ended == [1]
    assert window.running.text() == "PCSX2 was ended."
    assert not window.exit_button.isEnabled()
    window.pcsx2_end = lambda: []
    window.on_exit_pcsx2()
    assert window.running.text() == "PCSX2 was not running."
    window.close()


def test_pcsx2_running_and_end_read_proc(tmp_path):
    """PCSX2's process is found by its name, and ending it ends what it started first."""
    proc = tmp_path / "proc"
    for pid, comm, state, parent in ((10, "pcsx2-qt", "S", 1), (20, "child", "S", 10), (30, "bash", "S", 1)):
        (proc / str(pid)).mkdir(parents=True)
        (proc / str(pid) / "comm").write_text(comm + "\n")
        (proc / str(pid) / "stat").write_text(f"{pid} ({comm}) {state} {parent} 0\n")
    assert memcards.pcsx2_running(proc)
    sent: list[int] = []
    assert processes.end(processes.find(memcards.is_pcsx2, proc), proc, kill=lambda pid, sig: sent.append(pid))
    assert sent == [20, 10]
    (proc / "10" / "stat").write_text(f"10 ({"pcsx2-qt"}) Z 1 0\n")
    assert not memcards.pcsx2_running(proc)


def test_view_logs_shows_the_emulators_log_too(qapp, folders):
    """View logs (owner, 26-11-2026): two radio buttons above the log choose the app's log or what PCSX2 printed
    (emulator.log beside it, which the run wrapper writes). The hint names the file shown. A line the app logs
    shows only while its own log is shown. Clear logs empties the log shown, with its older ones."""
    from pcsx2_manager import APP_NAME
    log = folders["log_path"]
    log.write_text("26-11-2026 10:00:00 INFO the app's line\n")
    emulator_log = log.with_name("emulator.log")
    emulator_log.write_text("26-11-2026 10:00:01 INFO PCSX2 started: ~/game\nprinted\n")
    older = log.with_name("emulator.log.1")
    older.write_text("old\n")
    window = _window(folders)
    page = window.log_page
    assert page.app_button.text() == APP_NAME and page.emulator_button.text() == "PCSX2"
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
