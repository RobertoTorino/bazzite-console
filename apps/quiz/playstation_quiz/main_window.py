# SPDX-License-Identifier: GPL-3.0-or-later
"""The main window: the headline, the row of tiles (Quick Quiz, Scores & Trophies, Music and Menu), then the quiz,
or the scores when they were opened. The quiz has no Back of its own: Escape in a round returns to the categories,
and on the categories it closes the window. The scores' Back, or Escape, returns to the quiz. The Menu tile adds the
app to Steam (a non-Steam game, for Game Mode) and takes it out again."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PyQt6.QtCore import QThread, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import (QApplication, QHBoxLayout, QMainWindow, QMenu, QMessageBox, QStackedWidget, QVBoxLayout,
                             QWidget)

from bazzite_console_core import steam, theme
from bazzite_console_core.platform import xdg_open
from bazzite_console_core.settings import open_settings, restore_geometry, save_geometry

from . import APP_NAME, INFO, LOGO_PATH, REPO_URL, __version__
from . import steam_shortcut
from .pages import Page
from .quiz import CATEGORIES, QUICK, State
from .quiz_page import QuizPage
from .scores import ScoreStore
from .scores_page import ScoresPage
from .style import label
from .tiles import CIRCLE, SQUARE, Tile

ABOUT = (f"<b>{APP_NAME} {__version__}</b><br><br>"
         "PlayStation questions in rounds against the clock. The app keeps your scores and the trophies of "
         "perfect rounds.<br><br>"
         f"<a href='{REPO_URL}'>{REPO_URL}</a><br><br>GPL-3.0-or-later.")


class SteamWorker(QThread):
    """Steam's shortcut file is changed with Steam closed, which takes a while: off the window's thread."""

    done = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, action: Callable[[], bool], verb: str, parent=None):
        super().__init__(parent)
        self.action = action
        self.verb = verb

    def run(self) -> None:
        try:
            restarted = self.action()
        except (steam_shortcut.NotInstalled, steam.SteamError, steam.ShortcutError, OSError) as error:
            self.failed.emit(str(error))
            return
        self.done.emit(f"{APP_NAME} {self.verb} Steam." + (" Steam was started again." if restarted else ""))


class MainWindow(QMainWindow):
    def __init__(self, store: ScoreStore | None = None, steam_dir: Path | None = None, opener=xdg_open,
                 launcher: Path | None = None):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.resize(1120, 920)
        self.setMinimumSize(1040, 880)                  # a round's question on two lines under the banner and tiles
        self.opener = opener
        self.steam_dir = steam_dir
        self.launcher = launcher
        self.worker: SteamWorker | None = None
        self.settings = open_settings(INFO)
        self.store = store or ScoreStore()

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # No icon, no name and no Steam state (owner, 02-12-2026): one big headline with a line under it, then a row
        # of four tiles: Quick Quiz, Scores & Trophies, Music and Menu.
        # Beta (owner, 03-12-2026): an orange banner over the window while the quiz is being improved.
        self.beta_banner = label("Beta: in active development")
        self.beta_banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.beta_banner.setStyleSheet(f"background:{theme.ORANGE}; color:white; font-size:16px; font-weight:800; "
                                       "border-radius:8px; padding:6px;")
        root.addWidget(self.beta_banner)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        self.headline = label("PlayStation Quiz", headline=True)
        titles.addWidget(self.headline)
        titles.addWidget(label(f"Ten questions a round, against the clock, in {len(CATEGORIES)} categories. "
                               "A perfect round earns a trophy.", muted=True, wrap=True))
        titles.itemAt(1).widget().setStyleSheet("font-size:15px;")
        root.addLayout(titles)
        root.addSpacing(8)

        self.quiz = QuizPage(self.store, self.settings)
        self.quiz.back_button.hide()                    # the quiz is the home page: nothing to go back to
        self.quiz.quick_button.clicked.connect(self.quick_quiz)
        self.scores_button = Tile("○", CIRCLE, "Scores & Trophies", "Your best rounds and the trophies of "
                                  "perfect rounds.", "Your best scores and the trophies you earned")
        self.scores_button.clicked.connect(lambda: self.open("scores"))
        self.settings_button = Tile("□", SQUARE, "Menu", "Add to Steam, the project page and About.",
                                    "Add to Steam, the project page, about the app")
        self.settings_menu = QMenu(self.settings_button)
        self.add_steam_action = self.settings_menu.addAction("Add to Steam (Game Mode)", self.add_to_steam)
        self.remove_steam_action = self.settings_menu.addAction("Remove from Steam", self.remove_from_steam)
        self.settings_menu.addSeparator()
        self.settings_menu.addAction("Project page", lambda: self.open_url(REPO_URL))
        self.settings_menu.addAction("About", self.about)
        self.settings_button.set_tile_menu(self.settings_menu)
        tiles = QHBoxLayout()
        tiles.setSpacing(16)
        for tile in (self.quiz.quick_button, self.scores_button, self.quiz.mute_button, self.settings_button):
            tiles.addWidget(tile, 1)
        root.addLayout(tiles)

        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.pages: dict[str, Page] = {
            "quiz": self.quiz,
            "scores": ScoresPage(self.store),
        }
        for page in self.pages.values():
            page.back.connect(self.back)
            page.status.connect(self.show_status)
            self.stack.addWidget(page)
        self.statusBar().showMessage("Ready.")

        if not restore_geometry(self, self.settings):
            self.resize(1120, 920)
        QApplication.instance().aboutToQuit.connect(self._save_settings)
        self.refresh_steam_state()
        QTimer.singleShot(0, lambda: self.open("quiz"))

    # -- navigation ---------------------------------------------------------------------------------------------

    @property
    def current_page(self) -> Page | None:
        widget = self.stack.currentWidget()
        return widget if isinstance(widget, Page) else None

    def open(self, key: str) -> None:
        """Open a page: the quiz (on its categories) or the scores."""
        page = self.pages[key]
        current = self.current_page
        if current is not None and current is not page:
            current.deactivate()
        self.stack.setCurrentWidget(page)
        page.activate()
        page.first_focus().setFocus(Qt.FocusReason.OtherFocusReason)

    def quick_quiz(self) -> None:
        """The Quick Quiz tile: a quick round, from the scores too."""
        if self.current_page is not self.quiz:
            self.open("quiz")
        self.quiz.start(QUICK)

    def back(self) -> None:
        """From the scores, back to the quiz's categories."""
        self.open("quiz")
        self.statusBar().showMessage("Ready.")

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802  (Qt's name)
        """Escape leaves the scores, or a round for the categories; on the categories it is left to core's exit_keys,
        which closes the window."""
        if event.key() == Qt.Key.Key_Escape:
            if self.current_page is not self.quiz:
                self.back()
                event.accept()
                return
            if self.quiz.quiz.state is not State.SELECTING:
                self.quiz.show_categories()
                event.accept()
                return
        super().keyPressEvent(event)

    def show_status(self, text: str) -> None:
        self.statusBar().showMessage(text, 8000)

    def open_url(self, url: str) -> None:
        if self.opener(url):
            self.show_status(f"Opened {url} in the browser.")
        else:
            self.show_status("No browser could be started (xdg-open is missing).")

    def about(self) -> None:
        QMessageBox.about(self, f"About {APP_NAME}", ABOUT)

    # -- Steam --------------------------------------------------------------------------------------------------

    def _steam_folder(self) -> Path | None:
        return self.steam_dir or steam.find_steam()

    def refresh_steam_state(self) -> None:
        """The Menu's Steam items: off without Steam or while Steam's file changes, Remove only for an app in Steam.
        The window shows no Steam state of its own (owner, 02-12-2026)."""
        folder = self._steam_folder()
        if folder is None:
            self.add_steam_action.setEnabled(False)
            self.remove_steam_action.setEnabled(False)
            return
        present = steam_shortcut.in_steam(folder)
        self.add_steam_action.setEnabled(self.worker is None)
        self.remove_steam_action.setEnabled(present and self.worker is None)

    def _confirm_steam(self, what: str, outcome: str) -> bool:
        if steam.game_mode():
            QMessageBox.information(self, APP_NAME, f"Switch to Desktop Mode to {what}: Steam has to close while "
                                                    "its files change, and closing it from Game Mode ends the session.")
            return False
        text = f"{APP_NAME} will be {outcome} for every Steam user."
        if steam.steam_running():
            text += " Steam closes while its shortcut file changes and starts again afterwards."
        answer = QMessageBox.question(self, APP_NAME, text + " Continue?",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.Yes)
        return answer == QMessageBox.StandardButton.Yes

    def add_to_steam(self) -> None:
        if self.worker is not None or not self._confirm_steam("add it to Steam", "added as a non-Steam game"):
            return
        self._run_steam(lambda: steam_shortcut.add(LOGO_PATH, self.launcher, self._steam_folder()), "was added to")

    def remove_from_steam(self) -> None:
        if self.worker is not None or not self._confirm_steam("remove it from Steam",
                                                              "removed from the non-Steam games"):
            return
        self._run_steam(lambda: steam_shortcut.remove(LOGO_PATH, self.launcher, self._steam_folder()),
                        "was removed from")

    def _run_steam(self, action: Callable[[], bool], verb: str) -> None:
        self.add_steam_action.setEnabled(False)
        self.remove_steam_action.setEnabled(False)
        self.show_status("Changing Steam's shortcuts...")
        self.worker = SteamWorker(action, verb, self)
        self.worker.done.connect(self._steam_done)
        self.worker.failed.connect(self._steam_failed)
        self.worker.finished.connect(self._steam_finished)
        self.worker.start()

    def _steam_done(self, message: str) -> None:
        self.show_status(message)

    def _steam_failed(self, message: str) -> None:
        self.show_status(message)
        QMessageBox.warning(self, APP_NAME, message)

    def _steam_finished(self) -> None:
        if self.worker is not None:
            self.worker.deleteLater()
            self.worker = None
        self.refresh_steam_state()

    # -- settings -----------------------------------------------------------------------------------------------

    def _save_settings(self) -> None:
        save_geometry(self, self.settings)
        self.settings.sync()

    def closeEvent(self, event) -> None:  # noqa: N802  (Qt's name)
        current = self.current_page
        if current is not None:
            current.deactivate()
        self._save_settings()
        super().closeEvent(event)
