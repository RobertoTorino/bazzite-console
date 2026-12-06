# SPDX-License-Identifier: GPL-3.0-or-later
"""The window: the apps of the improvements table on the left, and the chosen app's description, improvements and
status on the right. Save writes the app's row into the file and nothing else. Moving to another app or closing with
changes not saved asks first (owner, 06-12-2026: "I select an app then type in the needed improvements, save it and
the table gets updated")."""

from __future__ import annotations

from html import escape
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QLabel,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from bazzite_console_core.nexus import RED, header as nexus_header
from bazzite_console_core.platform import private
from bazzite_console_core.widgets import ActionPill, InfoButton, RefreshButton, StatusText, hint_label, same_width

from . import APP_NAME, CHECKOUT, TABLE
from .table import Row, read, save

WIKI = "https://robertotorino.github.io/bazzite-console/development/dashboard/#improvements"
ABOUT = ("Nexus Improvements fills in the improvements table, IMPROVEMENTS.md in the root of the checkout. "
         "Choose an app on the left. Type the improvements it needs, one per line, and choose its status. "
         "<b>Save</b> writes them into the app's row. The rest of the file stays as it is. "
         "<b>Open…</b> opens another table with the same columns. "
         f"<a href='{WIKI}'>Wiki</a>")
STATUSES = ("", "Open", "Done")              # the two statuses (owner, 06-12-2026)
FILLED = "● "                                 # before an app whose row has improvements or a status
EMPTY = "    "


class MainWindow(QMainWindow):
    def __init__(self, path: Path = TABLE):
        """*path*: IMPROVEMENTS.md, or a test's own table."""
        super().__init__()
        self.path = path
        self.rows: list[Row] = []
        self.current: Row | None = None
        self.setWindowTitle(APP_NAME)
        self.resize(1280, 720)

        central = QWidget()
        layout = QVBoxLayout(central)
        header = nexus_header(APP_NAME, CHECKOUT)  # the checkout's commit, never a version
        self.state = StatusText("Looking")
        header.add_state(self.state)
        header.add_action(InfoButton(ABOUT, "What Nexus Improvements does"))
        self.refresh_button = RefreshButton("Read the table again")
        self.refresh_button.clicked.connect(self.reload)
        header.add_action(self.refresh_button)
        self.save_pill = ActionPill("Save", "This app", "Write the improvements and status into the table (Ctrl+S)")
        self.save_pill.clicked.connect(self.save)
        self.open_pill = ActionPill("Open…", "Another table", "Open another improvements table")
        self.open_pill.clicked.connect(self.choose)
        pills = [self.save_pill, self.open_pill]
        same_width(pills)
        for pill in pills:
            header.add_second(pill)
        header.second_row.addStretch(1)
        layout.addLayout(header)
        layout.addWidget(hint_label("Choose an app. Type its improvements, one per line, and choose its status. "
                                    "<b>Save</b> writes them into the table."))

        self.apps = QListWidget()
        self.apps.currentRowChanged.connect(self.choose_app)
        right = QWidget()
        form = QVBoxLayout(right)
        form.setContentsMargins(0, 0, 0, 0)
        self.title = QLabel()
        self.title.setStyleSheet("font-size:18px; font-weight:700;")
        self.description = QLabel()
        self.description.setWordWrap(True)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("One improvement per line")
        self.text.textChanged.connect(self._enable)
        self.status = QComboBox()
        self.status.currentTextChanged.connect(self._enable)
        form.addWidget(self.title)
        form.addWidget(self.description)
        form.addWidget(QLabel("<b>Improvements needed</b>"))
        form.addWidget(self.text, 1)
        form.addWidget(QLabel("<b>Status</b>"))
        form.addWidget(self.status)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self.apps)
        splitter.addWidget(right)
        splitter.setChildrenCollapsible(False)
        splitter.setSizes([420, 860])
        layout.addWidget(splitter, 1)
        self.line = QLabel()
        self.line.setWordWrap(True)
        layout.addWidget(self.line)
        self.setCentralWidget(central)
        QShortcut(QKeySequence.StandardKey.Save, self, self.save)
        self.reload()

    # --- the table ---------------------------------------------------------------------------------------------
    def reload(self) -> None:
        """Reads the table again and keeps the chosen app chosen."""
        if self.changed() and not self.ask():
            return
        keep = self.current.name if self.current else None
        try:
            self.rows = read(self.path)
        except OSError:
            self.rows = []
        self.current = None
        self.apps.blockSignals(True)
        self.apps.clear()
        for row in self.rows:
            self.apps.addItem((FILLED if row.filled else EMPTY) + row.name)
        self.apps.blockSignals(False)
        if not self.rows:
            self._show(None)
            self.state.set_status("No table", "bad", private(self.path))
            self.say(f"There is no improvements table in {private(self.path)}. Open… opens another one.", ok=False)
        else:
            names = [row.name for row in self.rows]
            self.apps.setCurrentRow(names.index(keep) if keep in names else 0)
            self.state.set_status(f"{len(self.rows)} apps", "neutral", private(self.path))
            self.say(f"The table is {private(self.path)}.")
        self._enable()

    def choose(self) -> None:
        if self.changed() and not self.ask():
            return
        chosen, _ = QFileDialog.getOpenFileName(self, "Open an improvements table", str(self.path.parent),
                                                "Markdown (*.md);;All files (*)")
        if chosen:
            self.path = Path(chosen)
            self.current = None
            self.reload()

    def choose_app(self, index: int) -> None:
        if 0 <= index < len(self.rows) and self.current is self.rows[index]:
            return
        if self.changed() and not self.ask():
            self.apps.blockSignals(True)
            self.apps.setCurrentRow(self.rows.index(self.current))
            self.apps.blockSignals(False)
            return
        self._show(self.rows[index] if 0 <= index < len(self.rows) else None)

    def _show(self, row: Row | None) -> None:
        self.current = row
        for widget in (self.text, self.status):
            widget.blockSignals(True)
        self.title.setText(escape(row.name) if row else "")
        self.description.setText(escape(row.description) if row else "")
        self.text.setPlainText(row.improvements if row else "")
        self.status.clear()
        statuses = list(STATUSES) + sorted({r.status for r in self.rows if r.status and r.status not in STATUSES})
        self.status.addItems(statuses)
        self.status.setCurrentText(row.status if row else "")
        for widget in (self.text, self.status):
            widget.blockSignals(False)
        self.text.setEnabled(row is not None)
        self.status.setEnabled(row is not None)
        self._enable()

    def changed(self) -> bool:
        """True when the chosen app's improvements or status differ from its row."""
        row = self.current
        return row is not None and (self.text.toPlainText().strip() != row.improvements
                                    or self.status.currentText().strip() != row.status)

    def save(self) -> None:
        if not self.changed():                  # what is saved already cannot be saved again
            return
        name = self.current.name
        try:
            saved = save(self.path, name, self.text.toPlainText(), self.status.currentText())
        except (OSError, KeyError):
            self.say(f"{name} could not be saved. Its row is not in {private(self.path)} anymore.", ok=False)
            return
        index = self.rows.index(self.current)
        self.rows[index] = self.current = saved
        self.apps.item(index).setText((FILLED if saved.filled else EMPTY) + saved.name)
        self.say(f"{name} is saved.")
        self._enable()

    def ask(self) -> bool:
        """Asks to save the changes first. True when the window may go on: saved, or not saved on purpose."""
        answer = QMessageBox.question(
            self, APP_NAME, f"Save the changes to {self.current.name}?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Save)
        if answer == QMessageBox.StandardButton.Save:
            self.save()
            return not self.changed()
        if answer == QMessageBox.StandardButton.Discard:
            self._show(self.current)        # the row as it is in the file
            return True
        return False

    # --- the window --------------------------------------------------------------------------------------------
    def _enable(self) -> None:
        self.save_pill.setEnabled(self.changed())

    def say(self, text: str, ok: bool = True) -> None:
        self.line.setText(escape(text))
        self.line.setStyleSheet("font-weight:600;" + ("" if ok else f"color:{RED};"))

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 (Qt override)
        if self.changed() and not self.ask():
            event.ignore()
            return
        super().closeEvent(event)
