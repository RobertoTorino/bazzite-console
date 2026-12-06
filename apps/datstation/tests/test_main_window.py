# SPDX-License-Identifier: GPL-3.0-or-later
"""The window: the tiles open their pages and Back or Escape returns, the user guides open the browser, the Steam
state and the news page with a test feed."""

from __future__ import annotations

from pathlib import Path

import pytest
from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QMessageBox

from bazzite_console_core import steam

from datstation import news
from datstation.front_page import COLUMNS, FEATURES, KEYS, ROWS
from datstation.main_window import GUIDES_URL, MainWindow
from conftest import FIXTURES


@pytest.fixture
def opened():
    return []


@pytest.fixture
def window(qapp, tmp_path, opened, monkeypatch):
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: pytest.fail(f"unexpected warning: {a[1:3]}"))
    monkeypatch.setattr(steam, "steam_running", lambda: False)
    monkeypatch.setattr(steam, "game_mode", lambda: False)
    steam_dir = tmp_path / "Steam" / "userdata" / "1000" / "config"
    steam_dir.mkdir(parents=True)
    launcher = tmp_path / "bin" / "ps5-datstation"
    launcher.parent.mkdir()
    launcher.write_text("#!/bin/sh\n")
    win = MainWindow(steam_dir=tmp_path / "Steam",
                     opener=lambda url: opened.append(url) or True, launcher=launcher)
    # No test reaches the network: a fetch still running when the window is collected aborts Python (a QThread
    # destroyed while it runs).
    win.pages["news"].feed_url = (FIXTURES / "feed.xml").resolve().as_uri()
    win.show()
    qapp.processEvents()
    yield win
    win.close()
    if win.pages["news"].worker is not None:
        win.pages["news"].worker.wait(10000)


def test_the_tiles_open_their_pages_and_back_returns(window, opened):
    assert window.stack.currentWidget() is window.front
    assert [tile.feature.key for tile in window.front.tiles] == list(KEYS)
    for key in ("history", "versions", "regions", "news"):
        window.front.tile(key).click()
        assert window.stack.currentWidget() is window.pages[key]
        assert window.pages[key].page_title in window.pages[key].title.text()
        window.pages[key].back_button.click()
        assert window.stack.currentWidget() is window.front
        assert window.focusWidget() is window.front.tile(key)
    window.open("regions")
    QTest.keyClick(window, Qt.Key.Key_Escape)
    assert window.stack.currentWidget() is window.front
    window.front.tile("guides").click()
    assert opened == [GUIDES_URL] and window.stack.currentWidget() is window.front


def test_arrow_keys_move_between_tiles(window):
    window.front.focus_tile("history")
    QTest.keyClick(window.front, Qt.Key.Key_Right)
    assert window.focusWidget() is window.front.tile("versions")
    QTest.keyClick(window.front, Qt.Key.Key_Down)                  # no tile below versions: the focus stays
    assert window.focusWidget() is window.front.tile("versions")
    QTest.keyClick(window.front, Qt.Key.Key_Left)
    QTest.keyClick(window.front, Qt.Key.Key_Down)
    assert window.focusWidget() is window.front.tile("news")
    QTest.keyClick(window.front, Qt.Key.Key_Left)
    assert window.focusWidget() is window.front.tile("guides")
    QTest.keyClick(window.front, Qt.Key.Key_Up)                    # the edge: the focus stays
    assert window.focusWidget() is window.front.tile("guides")
    window.front.focus_tile("news")
    QTest.keyClick(window.front, Qt.Key.Key_Down)                  # a Coming Soon slot below: the focus stays
    assert window.focusWidget() is window.front.tile("news")


def test_four_by_four_with_coming_soon_in_the_empty_slots(window):
    front = window.front
    assert len(front.tiles) + len(front.coming_soon) == COLUMNS * ROWS == 16
    assert all(not slot.isEnabled() and slot.text() == "Coming Soon" and slot.focusPolicy() == Qt.FocusPolicy.NoFocus
               for slot in front.coming_soon)
    row = [front.tiles[n] for n in range(COLUMNS)]
    widths = [tile.width() for tile in row]
    assert len({tile.y() for tile in row}) == 1 and max(widths) - min(widths) <= 1          # the columns share the width
    right = row[-1].mapTo(front, row[-1].rect().topRight()).x()
    assert right > front.width() - 40                                   # the row fills the width: no gap on the right


def test_the_menu_looks_like_back_and_the_state_stands_on_the_titles_baseline(window):
    assert window.settings_button.property("quiet") is True
    assert window.pages["history"].back_button.property("quiet") is True
    title, state = window.header.title, window.steam_state.label
    title_baseline = title.mapTo(window, title.rect().bottomLeft()).y() - title.fontMetrics().descent()
    state_baseline = state.mapTo(window, state.rect().bottomLeft()).y() - state.fontMetrics().descent()
    assert abs(title_baseline - state_baseline) <= 1


def test_the_steam_state_and_adding_to_steam(window, qapp, monkeypatch):
    assert window.steam_state.text() == "Not in Steam" and not window.remove_steam_action.isEnabled()
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(steam, "with_steam_closed", lambda change: change() or False)
    window.add_to_steam()
    assert window.worker is not None
    window.worker.wait(10000)
    QTest.qWait(50)
    assert window.steam_state.text() == "In Steam" and window.remove_steam_action.isEnabled()
    assert "was added to Steam" in window.statusBar().currentMessage()
    window.remove_from_steam()
    window.worker.wait(10000)
    QTest.qWait(50)
    assert window.steam_state.text() == "Not in Steam"


def test_adding_is_refused_in_game_mode(window, monkeypatch):
    monkeypatch.setattr(steam, "game_mode", lambda: True)
    told = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: told.append(a[2]))
    window.add_to_steam()
    assert window.worker is None and told and "Desktop Mode" in told[0]


def test_the_news_page_with_a_test_feed(window, opened, monkeypatch):
    page = window.pages["news"]
    page.feed_url = (FIXTURES / "feed.xml").resolve().as_uri()
    window.open("news")
    assert page.worker is not None
    page.worker.wait(10000)
    QTest.qWait(50)
    assert len(page.items) == 10 and "Example Racing" in page.view.toPlainText()
    page.on_link(QUrl(page.items[0].link))
    assert opened == [page.items[0].link]
    page.on_link(QUrl("https://example.com/"))
    assert opened == [page.items[0].link] and "Blocked" in window.statusBar().currentMessage()
    page.upcoming_button.click()
    assert opened[-1] == news.UPCOMING_URL
    page.show_error("HTTP 503 while loading the PlayStation feed.")
    assert "Could not load announcements" in page.view.toPlainText() and page.items == []


def test_a_launch_with_page_opens_that_page(window, monkeypatch):
    """The portal's PlayStation News symbol starts DatStation with --page news; the open window takes it too."""
    from datstation.__main__ import build_parser, open_pages
    assert build_parser().parse_known_args(["--page", "news"])[0].page == "news"
    with pytest.raises(SystemExit):
        build_parser().parse_known_args(["--page", "nowhere"])
    page = window.pages["news"]
    page.feed_url = (FIXTURES / "feed.xml").resolve().as_uri()
    open_pages(window, ["nowhere", "news"])
    assert window.stack.currentWidget() is page
    if page.worker is not None:
        page.worker.wait(10000)
    QTest.qWait(50)


def test_the_history_page_links(window, opened):
    page = window.pages["history"]
    window.open("history")
    assert "Lifetime totals" in page.view.toPlainText()
    page.on_link(QUrl("search:PlayStation 2 (2000)"))
    assert opened and opened[-1].startswith("https://www.google.com/search?q=PlayStation%202")
    assert "Searching the web for pictures of PlayStation 2 (2000)." in window.statusBar().currentMessage()


def test_the_versions_page_switches_systems(window):
    page = window.pages["versions"]
    window.open("versions")
    assert page.systems.currentRow() == 0 and "PlayStation 6" in page.view.toPlainText()
    page.systems.setCurrentRow(8)
    text = page.view.toPlainText()
    assert "PlayStation 1 System Software" in text and "DTL-H1000" in text and "46 versions" in text
    assert Path(page.folder).is_dir()
