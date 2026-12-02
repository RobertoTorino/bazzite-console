# SPDX-License-Identifier: GPL-3.0-or-later
"""The main window: the header with Refresh and the state boxes, a row of action pills (Install and Remove for
PCSX2 and for a BIOS, Add folder and Remove folder for the games; owner, 24-10-2026: pills in place of the three
numbered steps with buttons), the state of each (PCSX2, the BIOS, the game folders) in a line, then the tabs: the
games found, each with a box for Steam and how it fills the screen; the memory cards (memcard_page.py); and the
app's log. Downloading PCSX2, asking GitHub for a newer one and changing
Steam's files run off the GUI thread; nothing here needs root. The look is the app's own blue (style.py). Steam
artwork… takes the suite's SteamGridDB API key, with which Update Steam looks up the pictures for each game first
(core's covers).

PCSX2's own window holds its settings (PCSX2 settings, under the games; owner, 29-11-2026: the app's Settings tab
went, as in PS5 KytyPS5 Manager). The tab beside Your games, Start game, starts the chosen game directly, without
Steam, and Start in Steam starts it through Steam (owner, 29-11-2026). While PCSX2 is installed and not running,
the window keeps PCSX2's settings at what the app owns (pcsx2_settings.py), so a game goes straight into the game.
What the window says it also writes to the app's log (core's applog), shown in the View logs tab; PCSX2's last run (the game,
the play time, the controller, from PCSX2's own log) goes there too, once, when the window next looks.

The owner's order of 20-11-2026, PS5 shadPS4 Manager's, replaces the one above: the header's pills are PCSX2's (its
version, Install, Uninstall) and Refresh; the row under them the games' pills and Available in Steam, with Play
time where the emulator counts it; then two columns, the state lines and the installed version beside them; then the
tabs, Memory cards and the log's as View logs."""

from __future__ import annotations

import time
from html import escape
from collections.abc import Callable
from pathlib import Path

from PyQt6.QtCore import QProcess, QTimer, Qt
from PyQt6.QtGui import QCloseEvent, QResizeEvent
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QGridLayout, QHBoxLayout, QHeaderView,
                             QInputDialog, QLabel, QMainWindow, QMenu, QMessageBox, QPushButton,
                             QSizePolicy, QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from bazzite_console_core import SUITE_MANUAL_URL, applog, covers, sound, steam, upstream, window_title
from bazzite_console_core import __version__ as CORE_VERSION
from bazzite_console_core import keep, processes, renamed
from bazzite_console_core import builds, recorder
from bazzite_console_core.action_tab import ActionTab
from bazzite_console_core.builds_dialog import BuildsDialog, fill_menu
from bazzite_console_core.keep_dialog import KeepDialog
from bazzite_console_core.log_page import LogPage
from bazzite_console_core.platform import bin_home, notify, private, xdg_open
from bazzite_console_core.settings import SettingsStore
from bazzite_console_core.updates import ReleaseInfo, UpdateChecker, failure_text
from bazzite_console_core.widgets import AppHeader, InfoButton, MetricBox, StatusText, WrappedLabel, hint_label

from . import APP_ID, APP_NAME, INFO, LOGO_PATH, ROOT, __version__, catalogue, controllers, emulator, library, memcards
from . import pcsx2_settings
from . import shortcuts, style, userdata
from .games import Game, scan
from .memcard_page import MemcardPage

MANUAL_URL = f"{SUITE_MANUAL_URL}apps/pcsx2/"
STEAM_TIP = "Add the checked games to Steam and take out the others; Steam closes for it and starts again"
START_TIP = "Start the game chosen under Your games directly, without Steam"
START_STEAM_TIP = "Start the game chosen under Your games through Steam, as its shortcut in Steam does"
START_WAIT = 30                         # seconds Start game waits for PCSX2 to run
EXIT_TIP = "End PCSX2 at once, with no question. A game that is running ends without saving"
CLEAR_TIP = "Empty the app's log file, with the older ones kept beside it, and the View logs tab"
STEAM_ON = "Steam runs and is signed in. The games in Steam can start."
STEAM_OFF = "Steam does not run or is not signed in. Start Steam and sign in before you start a game."
STEAM_URL = "steam://open/games"        # Steam's library; Steam starts when it does not run
KINDS = {"iso": "ISO", "chd": "CHD", "cso": "CSO", "zso": "ZSO", "gz": "GZ"}
RUNNING = "PCSX2 is running: close it first, it would write its own settings over the change."
STEAM, GAME, SERIAL, KIND, FILE, SCREEN = range(6)          # the table's columns (the screen last; owner)
WIDTH = 900                             # the window opens this wide, and is never narrower (owner, 18-11-2026)
HEIGHT = 606                            # the window opens this high (owner, 18-11-2026); it was 800
GAMES, START, START_STEAM, MEMCARDS, LOG = range(5)         # the tabs
STREAM = "PCSX2"                        # PCSX2's sound stream, as PipeWire names it (core's sound)
SOUND_MUTED = sound.muted_text(STREAM)
# The emulator's line: the state alone, the same words in every manager (owner, 07-11-2026); the version and the
# advice are in its tip.
NOT_INSTALLED = "Not installed. Install it with the Install button."
INSTALLED = "Installed. Uninstall with the Uninstall button."
VERSIONS_TIP = "Put another installed PCSX2 build in use, or download one in the version manager"


RUNNING_REMOVE = "PCSX2 is running: close it first, then remove the game."
RUNNING_START = "PCSX2 is running: close it first, then start the game."
UNINSTALL_GAME_TIP = ("Delete the game chosen under Your games from the disk: a window lists what would go, and you "
                      "uncheck what to keep; nothing is deleted before you confirm")


class Pcsx2Settings(SettingsStore):
    DEFAULTS: dict = {"session_logged": ""}     # PCSX2's log as last written into the app's log (its time)


def _with_info(state: QLabel, info: InfoButton) -> QWidget:
    """A state line with its info symbol right after it, at the top of its first line. The line is short, so it
    keeps to one line: wrapped, it took the narrowest width beside the symbol."""
    state.setWordWrap(False)
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)
    layout.addWidget(state)
    layout.addWidget(info, 0, Qt.AlignmentFlag.AlignTop)
    layout.addStretch(1)
    return row


class MainWindow(QMainWindow):
    CONTROLLER_POLL = 3000                  # ms: how often the window looks for a controller
    # The desktop notification when the window opens without a controller (owner, 28-11-2026); another in the tests.
    notify_desktop = staticmethod(notify)

    def __init__(self, home: Path | None = None, pcsx2_home: Path | None = None, steam_dir: Path | None = None,
                 run: Path | None = None, fetch: emulator.Download = emulator.download,
                 steam_closed=steam.with_steam_closed, steam_running=steam.steam_running,
                 newer_release=emulator.newer_release, pcsx2_running=memcards.pcsx2_running,
                 pcsx2_end=memcards.end_pcsx2,
                 covers_home: Path | None = None, covers_get: covers.Get = covers._get,
                 covers_key: Path | None = None, log_path: Path | None = None,
                 devices: Path = controllers.DEVICES, sound_state: Path | None = None,
                 user_home: Path | None = None, drives: Callable[[], list[Path]] = library.removable_drives,
                 open_url=xdg_open,
                 steam_play=steam.play, game_start=processes.start):
        """*home*: where the app installs PCSX2; *pcsx2_home*: PCSX2's own folder; *steam_dir*: Steam's folder
        (None: looked up); *run*: the run wrapper the shortcuts start; *fetch*: the download; *steam_closed* and
        *steam_running*: closing Steam for a change and asking whether it runs; *newer_release*: asks GitHub for a
        newer build; *pcsx2_running*: whether PCSX2 runs (its settings are not written then); *covers_home*,
        *covers_get* and *covers_key*: where the SteamGridDB pictures are kept, how SteamGridDB is asked and the
        suite's key file (tests never touch the real ones); *log_path*: the app's log file, as the View logs tab shows
        it (__main__ set it up); *devices*: the kernel's list of input devices, for the controller state;
        *sound_state*: WirePlumber's file with the volume the desktop remembers for PCSX2 (tests pass their own);
        *user_home*: the home folder with the app's own game folder, Games/PS2 (library.fixed); *drives*: the
        removable drives looked at for one; *open_url*: opens a URL on the desktop (Start game's steam:// address).
        *steam_play*: starts a game by its Steam address and waits until it runs (Start in Steam); *game_start*:
        starts a game directly, without Steam (the run wrapper and its arguments, Start game)."""
        super().__init__()
        self.setMinimumWidth(WIDTH)                     # never narrower (owner, 18-11-2026)
        self.resize(WIDTH, HEIGHT)
        self.home = home or emulator.emulator_home()
        self.pcsx2_home = pcsx2_home or userdata.pcsx2_home()
        self.steam_dir = steam_dir if steam_dir is not None else steam.find_steam()
        self.run_path = run or bin_home() / shortcuts.RUN_NAME
        self.fetch = fetch
        self.steam_closed = steam_closed
        self.steam_running = steam_running
        self.open_url = open_url
        self.steam_play = steam_play
        self.game_start = game_start
        self.covers_home = covers_home or covers.covers_home(APP_ID)
        self.covers_get = covers_get
        self.covers_key = covers_key
        self.pcsx2_running = pcsx2_running
        self.pcsx2_end = pcsx2_end
        self.user_home = user_home or Path.home()
        self.drives = drives
        self.log_path = log_path or applog.log_file(APP_ID)
        self.devices = devices
        self.sound_state = sound_state or sound.stream_properties()
        self.sound: tuple[float, bool] | None = None    # (volume, muted) Bazzite remembers for PCSX2; None: unknown
        self._sound_said = False                        # said once while it stays off
        self.unmute = sound.unmute                      # tests pass their own
        self.controllers: list[str] | None = None       # the controllers last seen; None before the first look
        self.log = applog.logger(APP_ID)
        self._newer_release = newer_release
        self.newer: ReleaseInfo | None = None           # PCSX2's newest build, when newer than the pinned one
        self.release_check = UpdateChecker(self)        # apart from the worker: it runs while the window opens
        self.release_check.finished.connect(self._release_found)
        self.release_check.failed.connect(self._release_check_failed)
        self.settings = Pcsx2Settings(INFO, self)
        self.worker = UpdateChecker(self)            # one job at a time off the GUI thread: a download or Steam
        self.worker.finished.connect(self._job_done)
        self.worker.failed.connect(self._worker_failed)
        self.games: list[Game] = []
        self.in_steam: dict[str, str] = {}
        self.moved: dict[str, str] = {}               # a game found again under another name: its file in Steam
        self._moved_said: set[str] = set()
        self.no_cover: set[str] = set()               # games in Steam not yet looked up on SteamGridDB, with a key
        self.doubles: dict[str, int] = {}             # games in Steam more than once: how many shortcuts too many
        self._doubles_said: dict[str, int] = {}
        self.version = ""
        self.replaced = False                       # PCSX2 updated itself to a build the app was not tried with
        self._pin_noted = False                     # another release installed than the app brings: logged once
        self.bios: list[Path] = []
        self.folders: list[Path] = []
        self.catalogue_dir = emulator.appimage(self.home).parent    # PCSX2's titles and patches, beside its AppImage

        header = AppHeader(LOGO_PATH, APP_NAME, __version__)
        # The states on the right of the title row, ending at the middle of the last pill below them (owner,
        # 24-10-2026): a spacer of half that pill's width after them, set whenever the window's size changes.
        self.pill = StatusText(name="Installed")
        header.add_action(self.pill)
        self.controller = StatusText(name="Controller")   # beside it: whether a controller is connected
        header.add_action(self.controller)
        self.steam_state = StatusText(name="Steam")       # and whether Steam runs and is signed in (owner,
        header.add_action(self.steam_state)               # 22-11-2026): a game in Steam starts only then
        self._steam_on: bool | None = None
        self.states_spacer = QWidget()
        self.states_spacer.setFixedSize(0, 1)
        header.add_action(self.states_spacer)
        self.controller_timer = QTimer(self)
        self.controller_timer.setInterval(self.CONTROLLER_POLL)
        self.controller_timer.timeout.connect(self.show_controller)
        self.controller_timer.timeout.connect(self.show_steam)
        self.controller_timer.timeout.connect(self.show_exit)
        self.show_steam()
        self.controller_timer.start()
        self.refresh_pill = style.action_pill("Refresh", "Click to refresh", "Read the state again and look for games")
        self.refresh_pill.clicked.connect(self.refresh)
        # The version is a pill (owner, 20-11-2026, as shadPS4's own launcher): its menu puts another installed
        # build in use, or opens the version manager (core's builds_dialog).
        self.emulator_box = style.action_pill("—", "PCSX2 version", VERSIONS_TIP)
        self.versions_menu = QMenu(self)
        self.emulator_box.clicked.connect(self.on_versions_menu)
        self.steam_box = MetricBox("Available in Steam", style.BLUE)
        # The two links alone (owner, 18-11-2026), in the type of a pill's caption (Click to refresh): what the
        # app is for is in the wiki.
        self.intro = hint_label(style.caption_link(self, emulator.RELEASE_PAGE, "PCSX2's release notes") + " · "
                                + style.caption_link(self, MANUAL_URL, "Wiki"), follow_height=True)
        self.intro.setStyleSheet(style.CAPTION)

        # What there is to do, as pills the size of the header's, spread over the window's width (owner,
        # 24-10-2026): what it is for in large type (PCSX2, BIOS), what the pill does under it (Install,
        # Uninstall). The games and the BIOS dump are put in the app's own folder, Games/PS2 (owner, 03-11-2026:
        # fixed folders, no folder choosing): no pill chooses a folder or a file.
        self.install_pill = style.action_pill("PCSX2", "Install", f"Download PCSX2 {emulator.VERSION} from GitHub "
                                                                  f"(about {emulator.SIZE_MB} MB) and check it")
        self.install_pill.clicked.connect(self.on_install)
        self.remove_pill = style.action_pill("PCSX2", "Uninstall", "Remove the installed PCSX2; its own folder "
                                                                   "(BIOS, memory cards, settings) stays")
        self.remove_pill.clicked.connect(self.on_remove)
        self.bios_remove_pill = style.action_pill("BIOS", "Uninstall", "Take a BIOS dump out of PCSX2's BIOS "
                                                                       "folder and out of Games/PS2/BIOS, with the files "
                                                                       "beside it")
        self.bios_remove_pill.clicked.connect(self.on_remove_bios)
        # Games Uninstall (owner, 20-11-2026): a pill in place of the Remove game… button under the table
        self.remove_game_pill = style.action_pill("Games", "Uninstall", UNINSTALL_GAME_TIP)
        self.remove_game_pill.clicked.connect(self.on_remove_game)
        # Play time (owner, 18-11-2026): all games together, as PCSX2 counts it
        self.time_box = MetricBox("Play time", style.BLUE)
        # The owner's order (20-11-2026), as PS5 shadPS4 Manager's. The header: PCSX2's version, Install and
        # Uninstall, then Refresh. The row under it: the games' Uninstall, Available in Steam, the BIOS's Uninstall and Play time
        # (the Your games box went: the table lists them). Each row's pills share the width in equal parts.
        self.header_pills = [self.emulator_box, self.install_pill, self.remove_pill, self.refresh_pill]
        for box in self.header_pills:
            box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            header.add_second(box, 1)
        self.actions = [self.remove_game_pill, self.bios_remove_pill]    # the row's pills that act
        self.second_row = [self.remove_game_pill, self.steam_box, self.bios_remove_pill, self.time_box]
        actions = QHBoxLayout()
        actions.setSpacing(8)
        for pill in self.second_row:                    # each a quarter of the width, whatever the window's
            pill.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            actions.addWidget(pill, 1)

        grid = QGridLayout()                            # the state of each: PCSX2, the BIOS, the game folders
        grid.setColumnStretch(1, 1)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(6)
        self.emulator_state, self.bios_state, self.folders_state = (self._state_label() for _ in range(3))
        # The game folders by name, what goes in them behind the info symbol (owner, 12-11-2026).
        self.folders_info = InfoButton("", "About the game folder")
        self.bios_info = InfoButton("", "About the BIOS")
        infos = {self.bios_state: self.bios_info, self.folders_state: self.folders_info}
        for row, (name, state) in enumerate((("PCSX2", self.emulator_state), ("BIOS", self.bios_state),
                                             ("Game folder", self.folders_state))):
            grid.addWidget(self._name_label(name), row, 0)
            grid.addWidget(_with_info(state, infos[state]) if state in infos else state, row, 1)
        # A second column beside the states (owner, 20-11-2026): the PCSX2 version installed
        self.version_state = self._state_label()
        second = QGridLayout()
        second.setColumnStretch(1, 1)
        second.setHorizontalSpacing(14)
        second.setVerticalSpacing(6)
        second.addWidget(self._name_label("Installed version"), 0, 0)
        second.addWidget(self.version_state, 0, 1)
        # The recording's keys (owner, 02-12-2026: as PS5 KytyPS5 Manager shows them), where they are there: the
        # KDE desktop. The keys' line never widens the window: a long game folder beside it keeps the width.
        self.record_keys = [self._name_label("Recording"), QLabel(recorder.RECORD_KEYS),
                            self._name_label("Screenshot"), QLabel(recorder.SHOT_KEYS)]
        for n, label in enumerate(self.record_keys):
            label.setToolTip(recorder.KEYS_TIP)
            label.setVisible(recorder.keys_apply())
            second.addWidget(label, 1 + n // 2, n % 2)
        self.record_keys[1].setMinimumWidth(1)
        second.setRowStretch(3, 1)
        columns = QHBoxLayout()
        columns.setSpacing(14)
        columns.addLayout(grid, 1)
        columns.addLayout(second, 1)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["In Steam", "Game title", "ID", "Type", "File name",
                                              "Screen setting"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        head = self.table.horizontalHeader()
        for column, mode in enumerate((QHeaderView.ResizeMode.ResizeToContents, QHeaderView.ResizeMode.Stretch,
                                       QHeaderView.ResizeMode.ResizeToContents,
                                       QHeaderView.ResizeMode.ResizeToContents, QHeaderView.ResizeMode.Stretch,
                                       QHeaderView.ResizeMode.ResizeToContents)):
            head.setSectionResizeMode(column, mode)
        self.table.itemChanged.connect(lambda _item: self._update_buttons())

        # Exit PCSX2 (owner, 22-11-2026): the first button of the row, on while PCSX2 runs; a click ends it at once
        self.exit_button = QPushButton("Exit PCSX2")
        self.exit_button.setToolTip(EXIT_TIP)
        self.exit_button.clicked.connect(self.on_exit_pcsx2)
        self.show_exit()
        self.pcsx2_button = QPushButton("PCSX2 settings")
        self.pcsx2_button.setToolTip("Open PCSX2's own window for its settings, the controllers and its game list")
        self.pcsx2_button.clicked.connect(self.on_open_pcsx2)
        self.covers_button = QPushButton("Steam artwork…")
        self.covers_button.setToolTip("The SteamGridDB API key, one for the whole suite: with it, Update Steam "
                                      "gives each game its cover, banner and logo from SteamGridDB in Steam")
        self.covers_button.clicked.connect(self.on_covers)
        self.steam_button = style.primary_button("Update Steam", STEAM_TIP)
        self.steam_button.clicked.connect(self.on_update_steam)
        # Unmute (owner, 29-11-2026: from the Settings tab, which went): beside PCSX2 settings while Bazzite keeps PCSX2
        # muted only; a click turns its sound on again (core's sound.unmute), off the window's thread
        self.unmuting = UpdateChecker(self)
        self.unmuting.finished.connect(self._unmuted)
        self.unmuting.failed.connect(self._unmuting_failed)
        self.unmute_button = QPushButton("Unmute")
        self.unmute_button.setToolTip(f"Turn {STREAM}'s sound on again in Bazzite's sound settings, which keep it "
                                      "muted for every game until it is turned on")
        self.unmute_button.clicked.connect(self.on_unmute)
        self.unmute_button.hide()
        buttons = QHBoxLayout()
        # What the boxes, Screen setting and Start game do, behind an info symbol (owner, 18-11-2026, in place of a
        # line of text)
        self.steam_info = InfoButton("A checkmark before a game adds the game to Steam. Screen setting sets how it "
                                     "fills the screen. When you click Start in Steam, the game starts from "
                                     f"{style.link(self, STEAM_URL, 'Steam')}. Start game starts it directly, "
                                     "without Steam.", "About the games and Steam")
        self.steam_info.opens = lambda _url: self.open_steam()      # the app opens Steam itself (open_steam)
        buttons.addWidget(self.steam_info)
        buttons.addStretch(1)
        buttons.addWidget(self.exit_button)
        buttons.addWidget(self.pcsx2_button)
        buttons.addWidget(self.unmute_button)
        buttons.addWidget(self.covers_button)
        buttons.addWidget(self.steam_button)
        games_page = QWidget()
        games = QVBoxLayout(games_page)
        games.setContentsMargins(0, 8, 0, 0)
        games.addWidget(self.table, 1)
        games.addLayout(buttons)

        self.memcard_page = MemcardPage(self.pcsx2_home, self.pcsx2_running, self.log)
        # View logs (owner, 26-11-2026): the app's own log or what PCSX2 printed, chosen above it (core's
        # log_page)
        self.log_page = LogPage(APP_NAME, "PCSX2", self.log_path,
                                "Everything the app said and did, newest last, and each game started from Steam with "
                                "what PCSX2 logged about the run.")
        self.output = self.log_page.output
        self.tabs = QTabWidget()
        # The six tabs share the whole width, the last one up to the window\'s margin (owner, 18-11-2026)
        self.tabs.setDocumentMode(True)
        self.tabs.tabBar().setExpanding(True)
        self.tabs.tabBar().setDrawBase(False)           # no line over the tabs, which that mode draws
        self.tabs.addTab(games_page, "Your games")
        # Start game (owner, 12-11-2026): a tab that is a button, beside Your games, where the game is chosen (owner,
        # 18-11-2026). It starts the game directly, and Start in Steam through Steam (owner, 29-11-2026: two ways, as
        # PS5 KytyPS5 Manager; the Settings tab went for PCSX2's own window).
        self.start_tab = ActionTab(self.tabs, "Start game", START_TIP, self.on_start_game)
        self.steam_tab = ActionTab(self.tabs, "Start in Steam", START_STEAM_TIP, self.on_start_in_steam)
        self.tabs.addTab(self.memcard_page, "Memory cards")
        # The log's tab is View logs (owner, 20-11-2026)
        self.tabs.addTab(self.log_page, "View logs")
        # Clear logs (owner, 18-11-2026): beside the View logs tab, a tab that is a button and empties the log
        self.clear_tab = ActionTab(self.tabs, "Clear logs", CLEAR_TIP, self.on_clear_logs)

        self.running = WrappedLabel()
        self.running.setStyleSheet("font-weight:600;")
        self.running.setWordWrap(True)

        central = QWidget()
        lay = QVBoxLayout(central)
        lay.addLayout(header)
        lay.addWidget(self.intro)
        lay.addSpacing(4)
        lay.addLayout(actions)
        lay.addSpacing(4)
        lay.addLayout(columns)
        lay.addSpacing(6)
        lay.addWidget(self.tabs, 1)
        lay.addWidget(self.running)
        version = QLabel(f"{APP_NAME} {__version__} · core {CORE_VERSION} · PCSX2 {emulator.VERSION}")
        version.setStyleSheet("color:palette(placeholder-text);")
        lay.addWidget(version, 0, Qt.AlignmentFlag.AlignRight)
        self.setCentralWidget(central)
        style.apply(self)

        geometry = self.settings.window_state("geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        self.refresh()
        self.release_check.start(self._newer_release)

    @staticmethod
    def _name_label(name: str) -> QLabel:
        """What a state line is about, bold, with a colon (owner, 20-11-2026)."""
        label = QLabel(f"{name}:")
        label.setStyleSheet("font-weight:700;")
        label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        return label

    @staticmethod
    def _state_label() -> QLabel:
        label = WrappedLabel()                  # its lines count in the window's minimum height
        # Its links take a click too: without the second flag a click on one did nothing (owner, 24-10-2026, in
        # PS5 shadPS4 Manager's window, built the same way).
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse
                                      | Qt.TextInteractionFlag.LinksAccessibleByMouse)
        return label

    # --- State ------------------------------------------------------------------------------------------------

    def refresh(self) -> None:
        self.version = emulator.installed_version(self.home)
        self.replaced = bool(self.version) and emulator.replaced(self.home)
        self.catalogue_dir = emulator.appimage(self.home).parent
        if self.version and catalogue.missing(self.catalogue_dir):     # a PCSX2 installed before the app took it out
            emulator.take_catalogue(self.home)
        self.bios_dir = userdata.bios_dir(self.pcsx2_home)
        self.folders = library.fixed(self.user_home, self.drives)
        self.sync_bios()
        self.bios = userdata.bios_files(self.bios_dir)
        titles = catalogue.titles(self.catalogue_dir)
        self.games = scan(self.folders, titles)
        self.prepare_pcsx2()
        self.log_session(titles)
        try:
            self.in_steam = shortcuts.in_steam(self.steam_dir) if self.steam_dir else {}
            self.doubles = shortcuts.doubles(self.steam_dir) if self.steam_dir else {}
            self.no_cover = ({str(g.file) for g in self.games if str(g.file) in self.in_steam
                              and not covers.known(self.covers_home, shortcuts.cover_name(g))}
                             if covers.read_key(self.covers_key) else set())
        except OSError:
            self.in_steam, self.no_cover = {}, set()
            self.doubles = {}
        # A game renamed or moved after it was put in Steam keeps its mark (owner, 03-11-2026;
        # core's renamed): known by its code, else its file's size.
        found = {str(g.file): renamed.identity(g.serial, g.file) for g in self.games}
        known = renamed.load(self.settings.qsettings)
        self.moved = renamed.follow(known, found, self.in_steam)
        renamed.remember(self.settings.qsettings, known, found, self.in_steam)
        self._show_state()
        self._fill_table()
        # The same game in Steam more than once (owner, 20-11-2026): said once, and Update Steam leaves one
        if self.doubles and self.doubles != self._doubles_said:
            titles = {str(g.file): g.title for g in self.games}
            names = [f"{titles.get(key) or self.in_steam.get(key) or key} ({extra + 1} times)"
                     for key, extra in self.doubles.items()]
            self.say(f"In Steam more than once: {', '.join(names)}. Update Steam leaves one of each.", ok=False)
        self._doubles_said = dict(self.doubles)
        if self.moved and set(self.moved) != self._moved_said:
            self._moved_said = set(self.moved)
            titles = [g.title for g in self.games if str(g.file) in self.moved]
            self.say(f"Found again under a new name or in another folder, with its Steam mark: {', '.join(titles)}. "
                     "Update Steam brings the shortcut in Steam up to date.")
        self.memcard_page.load()
        self.show_controller()
        self.show_sound()

    def show_sound(self) -> None:
        """The volume Bazzite remembers for PCSX2 (muted or turned down, a game plays without a sound; owner,
        24-10-2026, as PS5 RPCS3 Manager's): said once in the line under the tabs while it stays off, with
        Unmute under the games while it is muted (owner, 29-11-2026: the Settings tab's Sound box went)."""
        self.sound = sound.stream_sound(STREAM, self.sound_state)
        _shown, text = sound.describe(STREAM, self.sound)
        muted = bool(self.sound and self.sound[1])
        if muted:
            text = SOUND_MUTED
        self.unmute_button.setVisible(muted)
        if text and not self._sound_said:
            self.say(text, ok=False)
        self._sound_said = bool(text)

    def on_unmute(self) -> None:
        """Unmute: PCSX2's sound turned on again in Bazzite's sound settings (core's sound.unmute), off the window's
        thread; the line under the tabs says how it went."""
        name, path, unmute = STREAM, self.sound_state, self.unmute

        def job():
            try:
                return True, unmute(name, path)
            except sound.SoundError as error:
                return False, str(error)
        if self.unmuting.start(job):
            self.unmute_button.setEnabled(False)
            self.say(f"Unmuting {STREAM}…")

    def _unmuting_failed(self, error: BaseException) -> None:
        """unmuting's job raised (in the app's log): said through _unmuted's failure path."""
        self._unmuted((False, failure_text(error, log_tab=True)))

    def _unmuted(self, result: tuple[bool, object]) -> None:
        ok, detail = result
        self.unmute_button.setEnabled(True)
        self._sound_said = True                         # what follows is said here, not again by show_sound
        if ok and detail is not None and not detail[1]:
            self.say(f"{STREAM}'s sound is on again in Bazzite's sound settings.")
        else:
            self.say(str(detail if not ok else f"{STREAM}'s sound did not come on in Bazzite's sound settings."),
                     ok=False)
        self.show_sound()

    def show_steam(self) -> None:
        """Steam's state beside the title, green while it runs and is signed in, red otherwise."""
        on = steam.signed_in(self.steam_dir)
        if on == self._steam_on:
            return
        self._steam_on = on
        self.steam_state.set_status("Steam signed in" if on else "Steam not signed in", "ok" if on else "bad",
                                    STEAM_ON if on else STEAM_OFF)

    def show_controller(self) -> None:
        """The controller state beside the title: a game started from Steam reads the controller that is there
        when it starts, so the window says when none is (switched off, asleep, not paired)."""
        found = controllers.connected(self.devices)
        if found == self.controllers:
            return
        first = self.controllers is None                # the window's first look
        self.controllers = found
        if found:
            self.controller.set_status("Controller connected" if len(found) == 1 else f"{len(found)} controllers",
                                       "ok", "Connected: " + ", ".join(found) + ". A game started from Steam "
                                       "reads it; Select + Start together quit the game.")
        else:
            self.controller.set_status("No controller", "warn",
                                       "No controller is connected: switch it on, or wake it, before starting a game "
                                       "from Steam. Without one, PCSX2 plays with the "
                                       "keyboard only and Select + Start cannot quit the game.")
            if first:           # said on the desktop too, as the run wrappers do (owner, 28-11-2026)
                self.notify_desktop(APP_NAME, "No controller connected",
                                    "Switch your controller on, or wake it, before you start a game.")
                self.log.warning("No controller was connected when the window opened.")

    def say(self, text: str, ok: bool = True) -> None:
        """What the window has to say: the line under the tabs, the View logs tab and the log file."""
        self.running.setStyleSheet("font-weight:600;" + ("" if ok else "color:#c62828;"))
        self.running.setText(text)
        self.note(text, ok)

    def note(self, text: str, ok: bool = True) -> None:
        """Into the View logs tab and the log file only: something that happened, not what the window is doing now."""
        (self.log.info if ok else self.log.error)(text)
        stamp = time.strftime(applog.DATE)
        self.log_page.add_line(f"{stamp} {'INFO' if ok else 'ERROR'} {text}")

    def on_clear_logs(self) -> None:
        """Clear logs (owner, 18-11-2026): the log the View logs tab shows emptied, the app's or the emulator's
        (owner, 26-11-2026), with the older ones kept beside it, and the tab with it. Said in the line under the
        tabs only, so the log stays empty."""
        failed = self.log_page.clear(APP_ID)
        if failed is not None:
            self.say(f"The log could not be cleared: {private(failed)}", ok=False)
            return
        self.running.setStyleSheet("font-weight:600;")
        self.running.setText("The log was cleared.")

    def show_exit(self) -> None:
        """Exit PCSX2 is on while PCSX2 runs."""
        self.exit_button.setEnabled(self.pcsx2_running())

    def on_exit_pcsx2(self) -> None:
        """Exit PCSX2 (owner, 22-11-2026): PCSX2 and everything it started end at once, with no question."""
        if self.pcsx2_end():
            self.say("PCSX2 was ended.")
        else:
            self.say("PCSX2 was not running.")
        self.show_exit()

    def on_open_pcsx2(self) -> None:
        """PCSX2 settings (owner, 18-11-2026, as PS5 PPSSPP Manager's): PCSX2's own window, through the run wrapper and
        without a game. The wrapper from the app folder when it is not installed yet (the app run from a checkout),
        as PS5 PPSSPP Manager does."""
        run = self.run_path if self.run_path.is_file() else ROOT / shortcuts.RUN_NAME
        if QProcess.startDetached(str(run), [])[0]:
            self.note("PCSX2's own window was opened.")
        else:
            self.say(f"PCSX2 could not be started: {private(run)} did not run.", ok=False)

    def open_steam(self) -> None:
        """The Steam link: Steam's library on the desktop (Steam starts when it does not run)."""
        if self.open_url(STEAM_URL):
            self.note("Steam was opened.")
        else:
            self.say("Steam could not be opened: xdg-open is missing.", ok=False)

    def log_session(self, titles: dict[str, str]) -> None:
        """PCSX2's last run, as its own log tells it, into the app's log once: the game (named as the catalog
        names it), how long it was played, until when, and with which controller. PCSX2 writes its log over at
        every start, so a run is lost when another follows before the window looks."""
        session = userdata.last_session(self.pcsx2_home)
        if session is None or not session.serial:               # no log, or no game in that run
            return
        mark = f"{session.ended:.6f}"
        if self.settings.get("session_logged") == mark:
            return
        self.settings.set("session_logged", mark)
        game = f"{titles[session.serial]} ({session.serial})" if session.serial in titles else session.serial
        length = userdata.played(session.seconds) if session.counted else f"about {userdata.played(session.seconds)}"
        until = time.strftime(applog.DATE, time.localtime(session.ended))
        pads = session.controllers
        with_ = (f"with the controller {pads[0]}" if len(pads) == 1 else
                 f"with the controllers {' and '.join(pads)}" if pads else "without a controller")
        self.note(f"{game} was played for {length} in PCSX2 {session.version or '?'}, until {until}, {with_}.")

    def prepare_pcsx2(self) -> bool:
        """PCSX2's settings brought to what the app owns, while PCSX2 is installed and does not run; what changed goes
        to the log. Whether they are as the app wants them."""
        if not self.version or self.pcsx2_running():
            return False
        try:
            done = pcsx2_settings.prepare(self.pcsx2_home)
        except OSError as error:
            self.say(f"PCSX2's settings could not be written: {error}", ok=False)
            return False
        if done:
            self.say(f"PCSX2 set up: {', '.join(done)}.")
        return True

    def sync_bios(self) -> None:
        """The BIOS dump put in Games/PS2/BIOS copied into PCSX2's bios folder, with the files beside it, once PCSX2
        is installed and while it does not run (owner, 03-11-2026: the app takes care of it); PCSX2 is made to use it
        when it names no dump that is there (prepare_pcsx2, which follows in refresh)."""
        if not self.version or self.pcsx2_running():
            return
        try:
            copied = userdata.sync_bios(library.bios_home(self.user_home), self.bios_dir)
        except OSError as error:
            self.say(f"The BIOS was not taken from {private(library.bios_home(self.user_home))}: {error}", ok=False)
            return
        if copied:
            self.say(f"BIOS taken from {private(library.bios_home(self.user_home))} into PCSX2: {', '.join(copied)}.")

    def _show_state(self) -> None:
        pinned = emulator.VERSION
        # The state alone in the line (owner, 07-11-2026), the version and the advice in the tip and the log once.
        self.emulator_state.setText(INSTALLED if self.version else NOT_INSTALLED)
        if not self.version:
            self.emulator_box.set_value("—")
            tip = (f"Install downloads PCSX2 {pinned}, the nightly this version of the app was made with, "
                   "checks it and sets it up. The app says when a newer build is out.")
        elif self.version != pinned:
            self.emulator_box.set_value(self.version)
            tip = (f"PCSX2 {self.version} is in use; it was not tried on the board. This version of the app was "
                   f"tried with {pinned}: Install puts it back in use.")
            if not self._pin_noted:
                self.note(tip)
                self._pin_noted = True
        elif self.replaced:
            self.emulator_box.set_value("other")
            tip = ("PCSX2 updated itself in its own window to a build this version of the app was not tried with. "
                   f"Install puts back {pinned}.")
        else:
            self.emulator_box.set_value(pinned)
            tip = f"PCSX2 {pinned}, the nightly this version of the app was made with"
        if self.newer is not None:              # in the tip and the log, so the line stays the state (owner)
            tip += (f"\nPCSX2 {self.newer.version} is out ({self.newer.published}). A later version of this app "
                    f"brings it, once it has been tried on the board: {self.newer.url}")
        self.emulator_state.setToolTip(tip)
        self.version_state.setText(escape(self.version) if self.version else "—")   # whole: the pill shortens it
        self.version_state.setToolTip(tip)

        page = style.link(self, userdata.BIOS_HELP_URL, "PCSX2's BIOS page")
        chosen = pcsx2_settings.chosen_bios(self.pcsx2_home)
        if self.bios:
            used = chosen if chosen in {p.name for p in self.bios} else self.bios[0].name
            others = [p.name for p in self.bios if p.name != used]
            # The dump's name alone (owner, 18-11-2026); the others there are in the tip
            self.bios_state.setText(f"<b>{escape(used)}</b>")
        else:
            others = []
            self.bios_state.setText("Not installed.")
        # What the BIOS is for and where it goes: the info symbol (owner, 12-11-2026)
        self.bios_info.set_text("PCSX2 needs the PS2's BIOS to start any game: dump it from your own console "
                                f"({page} says how), then put the .bin, with the files beside it, in "
                                f"{escape(private(library.bios_home(self.user_home)))}: the app copies it into "
                                "PCSX2.")
        self.bios_state.setToolTip((f"PCSX2 uses this BIOS; also there: {', '.join(others)}.\n" if others else "")
                                   + f"PCSX2's BIOS folder: {self.bios_dir}")
        self.bios_state.setOpenExternalLinks(True)

        # The app's own folders (owner, 03-11-2026): the home folder's, and a removable drive's when it has one.
        where = ", ".join(f"<b>{escape(private(f))}</b>" for f in self.folders)
        self.folders_state.setText(where)
        self.folders_info.set_text(f"Drop your games in {escape(private(self.user_home / library.GAMES_HOME))}, .ISO, "
                                   ".CHD, .CSO, .ZSO or .GZ. Drop your own BIOS in "
                                   f"{escape(private(library.bios_home(self.user_home)))}. A USB drive or an SD card "
                                   "with a Games/PS2 folder is also checked for content.")
        self.folders_state.setToolTip("\n".join(private(f) for f in self.folders))
        found = {str(g.file) for g in self.games}
        self.steam_box.set_value(str(len(found & set(self.in_steam))))
        self._show_play_time()

        if not self.version:
            self.pill.set_status("Not installed", "warn", "Install PCSX2 first.")
        elif not self.bios:
            self.pill.set_status("No BIOS", "warn", "PCSX2 needs the PS2's BIOS to start a game.")
        elif not self.games:
            self.pill.set_status("No games", "neutral", "Add the folder with your games.")
        else:
            self.pill.set_status("Ready", "ok", "PCSX2 and a BIOS are installed and games were found.")
        # For the portal's notice: the release is pinned (a newer one comes with a new version of the app), so the
        # app has no update of its own to announce; a notice from before is cleared.
        upstream.publish("pcsx2", [])

    def _show_play_time(self) -> None:
        """The time spent in all games together, as PCSX2 counts it (its playtime.dat); per game in the tip."""
        times = userdata.play_times(self.pcsx2_home)
        total = sum(seconds for seconds, _ in times.values())
        if not total:
            self.time_box.set_value("—", "PCSX2 counts the time spent in each game; none yet.")
            return
        titles = {g.serial: g.title for g in self.games if g.serial}
        lines = [f"{titles.get(serial, serial)}: {userdata.played(seconds)}, last played "
                 f"{time.strftime('%d-%m-%Y %H:%M', time.localtime(last))}"
                 for serial, (seconds, last) in sorted(times.items(), key=lambda t: -t[1][0]) if seconds]
        self.time_box.set_value(userdata.played(total), "The time spent in each game, as PCSX2 counts it:\n"
                                + "\n".join(lines))

    def _release_check_failed(self, _error: BaseException) -> None:
        """release_check's check raised (in the app's log): quiet, as when it finds nothing."""
        self._release_found(None)

    def _release_found(self, result: ReleaseInfo | None) -> None:
        self.newer = result
        if result is not None:
            self._show_state()
            self._update_buttons()
            self.note(f"PCSX2 {result.version} is out ({result.published}); a later version of this app brings it, "
                      f"once it has been tried on the board: {result.url}")

    def chosen(self) -> Game | None:
        """The game whose row is selected."""
        rows = self.table.selectionModel().selectedRows()
        return self.games[rows[0].row()] if rows and rows[0].row() < len(self.games) else None

    def _fill_table(self) -> None:
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.games))
        for row, game in enumerate(self.games):
            box = QTableWidgetItem()
            box.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            box.setCheckState(Qt.CheckState.Checked if str(game.file) in self.in_steam or str(game.file) in self.moved
                              else Qt.CheckState.Unchecked)
            box.setToolTip(f"In Steam {self.doubles[str(game.file)] + 1} times: Update Steam leaves one"
                           if str(game.file) in self.doubles else "In Steam" if str(game.file) in self.in_steam else
                           f"Found again under a new name: in Steam as {self.in_steam.get(self.moved[str(game.file)], '?')}; "
                           "Update Steam brings the shortcut up to date" if str(game.file) in self.moved else "Not in Steam")
            self.table.setItem(row, STEAM, box)
            kind = KINDS.get(game.kind, game.kind)
            for column, text in ((GAME, game.title), (SERIAL, game.serial), (KIND, kind), (FILE, game.file.name)):
                self.table.setItem(row, column, QTableWidgetItem(text))
            self.table.item(row, FILE).setToolTip(str(game.file))
            if game.kind != "iso":
                self.table.item(row, KIND).setToolTip("A compressed image is not looked into: the name is the "
                                                      "file's and there is no ID. PCSX2 plays it the same.")
            self.table.setCellWidget(row, SCREEN, self._screen_box(game))
        self.table.blockSignals(False)
        self._update_buttons()

    def _screen_box(self, game: Game) -> QComboBox:
        """How the game fills the screen: as it is, PCSX2's widescreen patch (when PCSX2 has one for it) or
        stretched; kept in the game's own settings in PCSX2."""
        box = QComboBox()
        if not game.crc:
            box.addItem(pcsx2_settings.SCREENS[pcsx2_settings.ORIGINAL], pcsx2_settings.ORIGINAL)
            box.setEnabled(False)
            box.setToolTip("A compressed image is not looked into, so its own settings in PCSX2 are not known")
            return box
        current = pcsx2_settings.read_screen(pcsx2_settings.game_settings(self.pcsx2_home, game.serial, game.crc))
        widescreen = catalogue.has_widescreen(self.catalogue_dir, game.serial, game.crc)
        for key, text in pcsx2_settings.SCREENS.items():
            if key != pcsx2_settings.WIDESCREEN or widescreen or current == key:
                box.addItem(text, key)
        box.setCurrentIndex(max(box.findData(current), 0))
        box.setToolTip("Original: the PS2's picture, with borders on a wide screen. "
                       + ("Widescreen: PCSX2's widescreen patch for this game. " if widescreen else
                          "PCSX2 has no widescreen patch for this game. ")
                       + "Fill screen: the picture stretched to fill the screen.")
        box.currentIndexChanged.connect(lambda _index, g=game, b=box: self.set_screen(g, b.currentData()))
        return box

    def ticked(self) -> list[Game]:
        return [g for row, g in enumerate(self.games)
                if self.table.item(row, STEAM).checkState() == Qt.CheckState.Checked]

    def steam_plan(self) -> tuple[list[Game], list[Game]]:
        """(games to add or bring up to date, games to take out): the ticked ones in, the others out, and the
        shortcuts of games no longer found out too."""
        add = self.ticked()
        found = {str(g.file) for g in self.games}
        remove = [g for g in self.games if str(g.file) in self.in_steam and g not in add]
        remove += [Game(Path(file), name) for file, name in self.in_steam.items() if file not in found]
        return add, remove

    def _update_buttons(self) -> None:
        idle = not self.worker.running
        installed_ = bool(self.version)
        self.refresh_pill.setEnabled(idle)
        self.install_pill.setEnabled(idle and (self.version != emulator.VERSION or self.replaced))
        self.emulator_box.setEnabled(idle)
        self.remove_pill.setEnabled(idle and installed_)
        self.bios_remove_pill.setEnabled(idle and bool(self.bios))
        self.covers_button.setEnabled(idle)
        self.pcsx2_button.setEnabled(idle and bool(self.version))
        self.remove_game_pill.setEnabled(idle and self.chosen() is not None)
        add, remove = self.steam_plan()
        named = shortcuts.names(add)        # a name in Steam that differs (one from before the prefix) is renamed
        changed = bool(remove) or bool(self.doubles) or any(self.in_steam.get(str(g.file)) != named[g.file] or str(g.file) in self.no_cover
                                      for g in add)
        self.steam_button.setEnabled(idle and changed and self.steam_dir is not None and not steam.game_mode())
        if self.steam_dir is None:
            self.steam_button.setToolTip("Steam was never started on this system: start it once first")
        elif steam.game_mode():
            self.steam_button.setToolTip("In Game Mode (a handheld's Steam session) Steam is the session itself: "
                                         "change it in Desktop Mode")
        else:
            self.steam_button.setToolTip(STEAM_TIP)

    # --- Actions ----------------------------------------------------------------------------------------------

    def _ask(self, title: str, text: str) -> bool:
        answer = QMessageBox.question(self, window_title(title), text)
        return answer == QMessageBox.StandardButton.Yes

    def _start(self, text: str, job) -> None:
        if self.worker.start(job):
            self.running.setStyleSheet("font-weight:600;")
            self.running.setText(text)
            self.log.info(text)
            self._update_buttons()

    def _worker_failed(self, error: BaseException) -> None:
        """worker's job raised (in the app's log): said through _job_done's failure path."""
        self._job_done((False, failure_text(error, log_tab=True)))

    def _job_done(self, result: tuple[bool, str]) -> None:
        ok, message = result[0], private(result[1])     # a path in an error: the user's folders as ~
        self.refresh()
        self.say(message, ok)

    def on_install(self) -> None:
        if not (self.home / emulator.VERSION / emulator.MEMBER).is_file() and not self._ask(
                "Install", f"Download PCSX2 {emulator.VERSION} from GitHub (about {emulator.SIZE_MB} MB)?\n\nIt is "
                f"checked against the SHA-256 this app was tried with before it is installed in {self.home}."):
            return
        home, fetch = self.home, self.fetch

        def job() -> tuple[bool, str]:
            try:
                return True, emulator.install(home, fetch)
            except (emulator.EmulatorError, OSError) as error:
                return False, f"PCSX2 was not installed: {error}"
        self._start(f"Downloading PCSX2 {emulator.VERSION}…", job)

    def on_versions_menu(self) -> None:
        """The version pill's menu: the builds installed, then Manage versions…."""
        fill_menu(self.versions_menu, self.home, emulator.MEMBER, emulator.VERSION, self.use_build,
                  self.on_versions)
        self.versions_menu.popup(self.emulator_box.mapToGlobal(self.emulator_box.rect().bottomLeft()))

    def use_build(self, folder: str) -> None:
        try:
            builds.use(self.home, folder, emulator.MEMBER)
        except (builds.BuildError, OSError) as error:
            self.say(f"PCSX2 {folder} was not put in use: {error}", ok=False)
            return
        self.refresh()
        self.say(f"PCSX2 {folder} is in use." + ("" if folder == emulator.VERSION else
                                                   " It was not tried on the board."))

    def on_versions(self) -> None:
        """The version manager (core's BuildsDialog): every build installed and every build on GitHub."""
        home, fetch = self.home, self.fetch
        dialog = BuildsDialog("PCSX2", home, emulator.MEMBER, emulator.tested(), emulator.available,
                              lambda build: emulator.install_build(home, build, fetch), self,
                              pill=style.action_pill, running=self.pcsx2_running)
        dialog.changed.connect(self.refresh)
        style.apply(dialog)
        dialog.exec()
        self.refresh()

    def on_remove(self) -> None:
        text = ("Remove the installed PCSX2, every build of it?\n\nIts own folder, with the BIOS, your memory cards, "
                "saves and settings, stays.")
        if self.in_steam:
            text += "\nThe games in Steam no longer start until it is installed again."
        if self._ask("Remove", text):
            emulator.remove(self.home)
            self.refresh()
            self.say("PCSX2 was removed.")

    def on_remove_bios(self) -> None:
        names = [p.name for p in self.bios]
        if not names:
            return
        name, ok = QInputDialog.getItem(self, window_title("Remove a BIOS"), "Take out of PCSX2's BIOS folder:",
                                        names, 0, False)
        if ok and name and self._ask("Remove a BIOS", f"Remove {name} from PCSX2's BIOS folder and from "
                                                      f"{private(library.bios_home(self.user_home))}, with the files "
                                                      "beside it under the same name?"):
            self.remove_bios(self.bios_dir / name)

    def remove_bios(self, dump: Path) -> None:
        """Takes the dump out of PCSX2's bios folder with its files; PCSX2 then uses another one, when there is."""
        if self.pcsx2_running():
            self.say(RUNNING, ok=False)
            return
        try:
            removed = userdata.remove_bios(dump)
            own = library.bios_home(self.user_home) / dump.name       # else the app would copy it in again
            if own.is_file():
                userdata.remove_bios(own)
        except OSError as error:
            self.say(f"{dump.name} was not removed: {error}", ok=False)
            return
        self.refresh()
        others = [p.name for p in self.bios]
        uses = f"PCSX2 uses {others[0]} now." if others else "PCSX2 has no BIOS now."
        self.say(f"{', '.join(removed) or dump.name} removed from PCSX2's BIOS folder. {uses}")

    def set_screen(self, game: Game, screen: str) -> None:
        if self.pcsx2_running():
            self.say(RUNNING, ok=False)
            self._fill_table()
            return
        try:
            pcsx2_settings.write_screen(pcsx2_settings.game_settings(self.pcsx2_home, game.serial, game.crc), screen)
        except OSError as error:
            self.say(f"{game.title}'s screen was not changed: {error}", ok=False)
            return
        self.say(f"{game.title}: {pcsx2_settings.SCREENS[screen].lower()}.")

    def on_remove_game(self) -> None:
        """Games Uninstall (Remove game… until 20-11-2026; owner, 03-11-2026: before deleting anything, let
        the user decide what to keep): a window lists what of the chosen game would go, a row each with its size,
        every row ticked; unticking keeps it, Delete marked deletes the rows still ticked (read-only files too) off
        the window's thread, its Steam shortcut through Steam, and Cancel deletes nothing. The memory cards stay."""
        game = self.chosen()
        if game is None:
            return
        if self.pcsx2_running():
            self.say(RUNNING_REMOVE, ok=False)
            return
        items, why = library.removal_items(game, str(game.file) in self.in_steam)
        if not items:
            self.say(why, ok=False)
            return
        if KeepDialog(f"Remove {game.title}", items, self).exec() != QDialog.DialogCode.Accepted:
            self.say("Nothing was deleted.")
            return
        chosen = keep.chosen(items)
        kept = [item.label for item in items if not item.delete]
        paths = [path for item in chosen for path in item.paths]
        take_out = any(item.key == library.STEAM_ITEM for item in chosen)
        folder, closed, run, existing = self.steam_dir, self.steam_closed, self.run_path, self.in_steam
        title = game.title

        def job() -> tuple[bool, str]:
            failed = keep.delete(paths)
            gone = [item.label for item in chosen if item.paths and not any(item.label.startswith(f.split(" (")[0])
                                                                                for f in failed)]
            if take_out and folder is not None:
                try:
                    closed(lambda: steam.write_shortcuts(folder, shortcuts.changes([], [game], run, LOGO_PATH, existing)))
                    gone.append("its shortcut in Steam")
                except (steam.SteamError, steam.ShortcutError, OSError) as error:
                    failed.append(f"its Steam shortcut ({error})")
            text = f"{title}: deleted {', '.join(gone) if gone else 'nothing'}."
            if kept:
                text += f" Kept: {', '.join(kept)}."
            if failed:
                text += f" Not deleted: {', '.join(failed)}."
            return not failed, text
        self._start(f"Deleting {title}…", job)

    def on_start_game(self) -> None:
        """The Start game tab (owner, 29-11-2026, as PS5 KytyPS5 Manager's): the chosen game started directly,
        without Steam, by the run wrapper with the arguments its shortcut in Steam passes (core's processes.start).
        Off the window's thread, the line says the game runs once PCSX2 does."""
        game = self.chosen()
        if game is None:
            self.say("Choose a game under Your games first: Start game starts the chosen one.", ok=False)
            return
        if self.worker.running:
            self.say("Wait until what runs now has finished, then start the game.", ok=False)
            return
        if not self.version:
            self.say("Install PCSX2 first: Start game starts the game in it.", ok=False)
            return
        if self.pcsx2_running():
            self.say(RUNNING_START, ok=False)
            return
        run = self.run_path if self.run_path.is_file() else ROOT / shortcuts.RUN_NAME
        command = [run, *shortcuts.arguments(game)]
        start, started, title = self.game_start, self.pcsx2_running, game.title

        def job() -> tuple[bool, str]:
            try:
                start(command)
            except OSError as error:
                return False, f"{title} was not started: {error}"
            for _ in range(START_WAIT):
                if started():
                    return True, f"{title} runs, started directly."
                time.sleep(1)
            return False, (f"{title} did not start within {START_WAIT} seconds. The emulator log under View logs "
                           "says why.")
        self._start(f"Starting {title}…", job)

    def on_start_in_steam(self) -> None:
        """The Start in Steam tab (Start game until 29-11-2026; owner, 12-11-2026): the chosen game started through
        Steam, as its shortcut there starts it (steam://rungameid/ with the shortcut's number). Off the window's thread, with core's play(): a
        Steam that does not run is started and waited for before the game's address is given, and the line says
        the game runs only once PCSX2 does (owner, 20-11-2026, first in PS5 shadPS4 Manager: Steam, started with
        the address, came up and never started the game)."""
        game = self.chosen()
        if game is None:
            self.say("Choose a game under Your games first: Start in Steam starts the chosen one in Steam.", ok=False)
            return
        if self.worker.running:
            self.say("Wait until what runs now has finished, then start the game.", ok=False)
            return
        number = (steam.shortcut_number(self.steam_dir, shortcuts.for_game(game))
                  if self.steam_dir is not None and str(game.file) in self.in_steam else None)
        if number is None:
            self.say(f"{game.title} is not in Steam yet: check it and press Update Steam first.", ok=False)
            return
        if self.pcsx2_running():
            self.say(RUNNING_START, ok=False)
            return
        url, title = steam.play_url(number), game.title
        play, open_url, started = self.steam_play, self.open_url, self.pcsx2_running

        def job() -> tuple[bool, str]:
            try:
                play(url, open_url, started)
            except steam.SteamError as error:
                return False, f"{title} was not started: {error}"
            return True, f"{title} runs, started through Steam."
        self._start(f"Starting {title} through Steam (Steam starts first when it does not run)…", job)

    def on_update_steam(self) -> None:
        if self.steam_dir is None:
            return
        if not self.run_path.is_file():
            self.say(f"The shortcuts run {self.run_path}, which is not there: install {APP_NAME} through the "
                     "portal first.", ok=False)
            return
        add, remove = self.steam_plan()
        if add and not self.version:
            self.say("Install PCSX2 first: the games in Steam start it.", ok=False)
            return
        text = f"{len(add)} game(s) in Steam" + (f", {len(remove)} taken out." if remove else ".")
        if self.doubles:
            text += f"\n{sum(self.doubles.values())} double shortcut(s) taken out: each game stays in Steam once."
        if self.steam_running():
            text += "\n\nSteam closes for it and starts again in the background."
        if not self._ask("Steam", text):
            return
        folder, closed, run, existing = self.steam_dir, self.steam_closed, self.run_path, self.in_steam
        key, home, get = covers.read_key(self.covers_key), self.covers_home, self.covers_get

        def job() -> tuple[bool, str]:
            # The covers first, off the GUI thread; the artwork is drawn here too, on QImage only.
            notes = (covers.fetch([(shortcuts.cover_name(g), g.title) for g in add], shortcuts.COVERS, key, home,
                                  get) if key else [])
            changes = shortcuts.changes(add, remove, run, LOGO_PATH, existing,
                                        found=lambda g: covers.art(home, shortcuts.cover_name(g), shortcuts.COVERS))
            found: dict[str, str] | None = {}
            extra: list[str] = []

            def change() -> None:
                # Read back right after the write, while Steam is still closed (owner, 03-11-2026:
                # "it still says 0 games in Steam"): whether the shortcuts were written
                # as the app reads them, before Steam touches the file. A failed read is said, not passed over.
                nonlocal found
                steam.write_shortcuts(folder, changes)
                try:
                    found = shortcuts.in_steam(folder)
                except OSError as error:
                    found = None
                    extra.append(f"Steam's file could not be read back: {error}")

            try:
                restarted = closed(change)
            except (steam.SteamError, steam.ShortcutError, OSError) as error:
                return False, "\n".join([*notes, f"Steam was not changed: {error}"])
            if found is not None:
                missing = [g.title for g in add if str(g.file) not in found]
                if missing:
                    extra.append(f"Read back from Steam's file, {len(add) - len(missing)} of the {len(add)} game(s) "
                                 f"are there: not {', '.join(missing)}.")
            again = " Steam was closed for it and starts again in the background." if restarted else ""
            return True, "\n".join([*notes, f"{len(add)} game(s) in Steam, under Non-Steam in the library"
                                              f"{f'; {len(remove)} taken out' if remove else ''}.{again}", *extra])
        self._start("Looking up covers and changing Steam's shortcuts…" if key else "Changing Steam's shortcuts…",
                    job)

    def on_covers(self) -> None:
        """Asks for the suite's SteamGridDB API key; empty turns the lookup off (the pictures kept stay in use)."""
        if covers.edit_key(self, self.covers_key, "Update Steam"):
            self.refresh()
            self.say("The SteamGridDB key was changed." if covers.read_key(self.covers_key) else
                     "The SteamGridDB key was taken out; the pictures kept stay in use.")

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 (Qt override)
        super().resizeEvent(event)
        QTimer.singleShot(0, self.place_states)         # once the pills below have their new width

    def place_states(self) -> None:
        """The states end at the middle of the last header pill: the spacer after them is half its width."""
        self.states_spacer.setFixedWidth(max(0, self.header_pills[-1].width() // 2))

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 (Qt override)
        busy = self.worker.running or self.memcard_page.worker.running
        if busy and not self._ask("Close", "A download, a change to Steam or a change to a memory card is still "
                                           "running. Close anyway?"):
            event.ignore()
            return
        self.worker.stop()
        self.release_check.stop()
        self.memcard_page.stop()
        self.controller_timer.stop()
        self.unmuting.stop()
        self.settings.set_window_state("geometry", self.saveGeometry())
        self.settings.sync()
        super().closeEvent(event)
