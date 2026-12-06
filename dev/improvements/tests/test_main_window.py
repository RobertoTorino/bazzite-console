# SPDX-License-Identifier: GPL-3.0-or-later
"""The window on a table in a temp folder: choosing an app, saving it, and the question before changes are lost."""

from __future__ import annotations

import pytest
from PyQt6.QtWidgets import QMessageBox

from nexus_improvements import APP_NAME, LOGO_PATH, TABLE
from nexus_improvements.main_window import EMPTY, FILLED, MainWindow
from test_table import TABLE as TEXT


@pytest.fixture
def path(tmp_path):
    found = tmp_path / "IMPROVEMENTS.md"
    found.write_text(TEXT, encoding="utf-8")
    return found


@pytest.fixture
def answer(monkeypatch):
    """The answer to the question before changes are lost, and the questions asked."""
    asked = []
    given = {"button": QMessageBox.StandardButton.Cancel}

    def question(_parent, _title, text, *_args):
        asked.append(text)
        return given["button"]

    monkeypatch.setattr(QMessageBox, "question", question)
    given["asked"] = asked
    return given


def test_the_app_reads_the_table_in_the_checkout():
    assert TABLE.name == "IMPROVEMENTS.md"
    assert TABLE.parent == LOGO_PATH.parents[3]


def test_the_window_lists_the_apps_and_shows_the_first(qapp, path):
    window = MainWindow(path)

    assert window.windowTitle() == APP_NAME
    assert [window.apps.item(i).text() for i in range(window.apps.count())] == [
        EMPTY + "PS5 Board Test", FILLED + "PS5 Fan Control"]
    assert window.title.text() == "PS5 Board Test"
    assert window.state.text() == "2 apps"
    assert not window.save_pill.isEnabled()          # nothing to save yet
    window.apps.setCurrentRow(1)
    assert window.text.toPlainText() == "Quieter at idle\nA curve for | pipes"
    assert window.status.currentText() == "Open"
    assert [window.status.itemText(i) for i in range(window.status.count())] == ["", "Open", "Done"]
    assert not window.status.isEditable()            # the two statuses only
    window.close()


def test_save_writes_the_row_and_marks_the_app(qapp, path):
    window = MainWindow(path)
    window.text.setPlainText("Faster start\nSmaller window")
    window.status.setCurrentText("Done")
    assert window.save_pill.isEnabled()

    window.save_pill.click()

    assert "| Faster start<br>Smaller window | Done |" in path.read_text(encoding="utf-8").split("\n")[5]
    assert window.apps.item(0).text() == FILLED + "PS5 Board Test"
    assert not window.save_pill.isEnabled()          # saved already
    assert window.line.text() == "PS5 Board Test is saved."
    window.close()


def test_moving_on_with_changes_asks_first(qapp, path, answer):
    window = MainWindow(path)
    window.text.setPlainText("Not saved yet")

    window.apps.setCurrentRow(1)                     # Cancel: stays on the app, with the text
    assert answer["asked"] == ["Save the changes to PS5 Board Test?"]
    assert window.apps.currentRow() == 0
    assert window.text.toPlainText() == "Not saved yet"

    answer["button"] = QMessageBox.StandardButton.Save
    window.apps.setCurrentRow(1)
    assert window.title.text() == "PS5 Fan Control"
    assert "| Not saved yet | |" in path.read_text(encoding="utf-8").split("\n")[5]

    window.text.setPlainText("Thrown away")
    answer["button"] = QMessageBox.StandardButton.Discard
    window.apps.setCurrentRow(0)
    window.apps.setCurrentRow(1)
    assert window.text.toPlainText() == "Quieter at idle\nA curve for | pipes"
    assert window.close()


def test_closing_with_changes_can_be_canceled(qapp, path, answer):
    window = MainWindow(path)
    window.text.setPlainText("Not saved yet")

    assert not window.close()
    answer["button"] = QMessageBox.StandardButton.Discard
    assert window.close()
    assert path.read_text(encoding="utf-8") == TEXT


def test_without_a_table_the_window_says_so(qapp, tmp_path):
    window = MainWindow(tmp_path / "IMPROVEMENTS.md")

    assert window.apps.count() == 0
    assert window.state.text() == "No table"
    assert "There is no improvements table" in window.line.text()
    assert not window.text.isEnabled()
    assert not window.save_pill.isEnabled()
    window.close()
