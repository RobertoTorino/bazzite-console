# SPDX-License-Identifier: GPL-3.0-or-later
"""The window: it opens on the quiz, the scores open and Back or Escape returns, Escape in a round returns to the
categories, the headline and the tiles, the Menu's Steam items, the quiz page through a round and the scores page."""

from __future__ import annotations

import random

import pytest
from PyQt6.QtCore import QSettings, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QLabel, QMessageBox

from bazzite_console_core import steam

from playstation_quiz import APP_ID, INFO, LOGO_PATH, ROOT, __version__
from playstation_quiz.main_window import MainWindow
from playstation_quiz.quiz import ALL, QUICK, State
from playstation_quiz.quiz_page import Music, QuizPage
from playstation_quiz.scores import ScoreStore
from playstation_quiz.style import MUTED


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
    launcher = tmp_path / "bin" / "ps5-playstation-quiz"
    launcher.parent.mkdir()
    launcher.write_text("#!/bin/sh\n")
    win = MainWindow(ScoreStore(tmp_path / "scores.json"), steam_dir=tmp_path / "Steam",
                     opener=lambda url: opened.append(url) or True, launcher=launcher)
    win.show()
    qapp.processEvents()
    yield win
    win.close()


def test_it_opens_on_the_quiz_and_the_scores_return_to_it(window, opened):
    quiz, scores = window.pages["quiz"], window.pages["scores"]
    assert window.stack.currentWidget() is quiz and quiz.screens.currentIndex() == 0
    assert not quiz.back_button.isVisible() and window.focusWidget() is quiz.quick_button
    assert window.scores_button.text() == "Scores & Trophies"                  # a label: one & shows one &
    window.scores_button.click()
    assert window.stack.currentWidget() is scores and "Best score" in scores.view.toPlainText()
    scores.back_button.click()
    assert window.stack.currentWidget() is quiz and window.focusWidget() is quiz.quick_button
    window.open("scores")
    QTest.keyClick(window, Qt.Key.Key_Escape)
    assert window.stack.currentWidget() is quiz
    window.settings_menu.actions()[3].trigger()                         # the menu's Project page
    assert opened == ["https://github.com/RobertoTorino/bazzite-console"]


def test_escape_in_a_round_returns_to_the_categories(window, questions):
    quiz = window.pages["quiz"]
    quiz.quiz.questions = questions
    quiz.start(ALL)
    assert quiz.screens.currentIndex() == 1
    QTest.keyClick(window, Qt.Key.Key_Escape)
    assert quiz.screens.currentIndex() == 0 and quiz.quiz.state is State.SELECTING and window.isVisible()


def test_the_headline_and_the_four_tiles(window):
    """No icon, no name and no Steam state at the top (owner, 02-12-2026): the headline, then the four tiles."""
    assert window.headline.text() == "PlayStation Quiz" and window.headline.isVisible()
    quiz = window.pages["quiz"]
    tiles = [quiz.quick_button, window.scores_button, quiz.mute_button, window.settings_button]
    assert [tile.text() for tile in tiles] == ["Quick Quiz", "Scores & Trophies", "Music On", "Menu"]
    assert all(tile.isVisible() and tile.property("tile") is True for tile in tiles)
    assert [tile.symbol.text() for tile in tiles] == ["△", "○", "×", "□"]
    assert not quiz.title.isVisible() and not hasattr(window, "steam_state")
    texts = " ".join(label.text() for label in window.findChildren(QLabel))
    assert "DatStation" not in texts and "Not in Steam" not in texts


def test_the_beta_banner_and_the_tiles_symbols(window):
    """An orange beta banner over the headline, and the four symbols drawn alike, as high as the tiles' names
    (owner, 03-12-2026)."""
    from bazzite_console_core import theme
    from playstation_quiz import tiles as tiles_module
    banner = window.beta_banner
    assert banner.text() == "Beta: in active development" and banner.isVisible()
    assert theme.ORANGE in banner.styleSheet()
    top = lambda widget: widget.mapTo(window, widget.rect().topLeft()).y()   # noqa: E731
    assert top(banner) < top(window.headline)
    quiz = window.pages["quiz"]
    tiles = [quiz.quick_button, window.scores_button, quiz.mute_button, window.settings_button]
    assert {tile.symbol.size().height() for tile in tiles} == {tiles_module.NAME_PX}
    assert {tile.symbol.size().width() for tile in tiles} == {tiles_module.NAME_PX}
    assert all(f"font-size:{tiles_module.NAME_PX}px" in tile.name.styleSheet() for tile in tiles)
    image = tiles[2].symbol.grab().toImage()                            # the cross is drawn, in its color
    assert any(image.pixelColor(x, y).name() == tiles_module.CROSS
               for x in range(image.width()) for y in range(image.height()))


def test_the_quick_quiz_tile_starts_a_round_from_the_scores(window, questions):
    quiz = window.pages["quiz"]
    quiz.quiz.questions = questions
    window.open("scores")
    quiz.quick_button.click()
    assert window.stack.currentWidget() is quiz and quiz.screens.currentIndex() == 1
    assert quiz.quiz.category == QUICK


def test_one_quiz_at_a_time(window, questions):
    """The Quick Quiz tile is off from a round's start to its results, and on again on the categories and the
    scores (owner, 02-12-2026)."""
    quiz = window.pages["quiz"]
    quiz.quiz.questions = questions
    tile = quiz.quick_button
    assert tile.isEnabled()
    quiz.start(ALL)
    assert not tile.isEnabled() and tile.name.styleSheet().startswith("color:" + MUTED)
    quiz.toggle_pause()
    assert not tile.isEnabled()
    quiz.toggle_pause()
    while quiz.quiz.state is State.PLAYING:
        quiz._answer(0)
        quiz.feedback_timer.stop()
        quiz._advance()
    assert quiz.screens.currentIndex() == 2 and not tile.isEnabled()
    quiz.show_categories()
    assert tile.isEnabled() and window.focusWidget() is tile
    quiz.start(ALL)
    window.open("scores")                                   # leaving the quiz ends the round
    assert tile.isEnabled()
    QTest.keyClick(window, Qt.Key.Key_Escape)
    quiz.start(ALL)
    QTest.keyClick(window, Qt.Key.Key_Escape)               # Escape leaves the round
    assert tile.isEnabled()


def test_the_menu_tile_and_adding_to_steam(window, qapp, monkeypatch):
    assert window.add_steam_action.isEnabled() and not window.remove_steam_action.isEnabled()
    assert window.settings_button.tile_menu is window.settings_menu
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(steam, "with_steam_closed", lambda change: change() or False)
    window.add_to_steam()
    assert window.worker is not None and not window.add_steam_action.isEnabled()
    window.worker.wait(10000)
    QTest.qWait(50)
    assert window.remove_steam_action.isEnabled()
    assert "was added to Steam" in window.statusBar().currentMessage()
    window.remove_from_steam()
    window.worker.wait(10000)
    QTest.qWait(50)
    assert window.add_steam_action.isEnabled() and not window.remove_steam_action.isEnabled()


def test_adding_is_refused_in_game_mode(window, monkeypatch):
    monkeypatch.setattr(steam, "game_mode", lambda: True)
    told = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: told.append(a[2]))
    window.add_to_steam()
    assert window.worker is None and told and "Desktop Mode" in told[0]


def test_the_quiz_page_plays_a_round(qapp, tmp_path, questions):
    store = ScoreStore(tmp_path / "scores.json")
    settings = QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope, "t", "t")
    page = QuizPage(store, settings, questions, Music(tmp_path / "no-music.ogg"))
    page.quiz.rng = random.Random(7)
    page.show()
    page.activate()
    assert page.screens.currentIndex() == 0 and page.category_buttons["ALL"].isVisible()
    assert page.category_buttons["PS1"].toolTip() == "4 questions"
    page.category_buttons["PS1"].click()
    assert page.screens.currentIndex() == 1 and page.tick_timer.isActive()
    question = page.quiz.current
    shown = [b for b in page.option_buttons if b.isVisible()]
    assert len(shown) == len(question.options) and shown[0].text().startswith("A: ")
    # A wrong answer: the right one turns green, the chosen one orange, the feedback names the right letter.
    wrong_index = next(i for i, o in enumerate(question.options) if o != question.correct)
    page._answer(wrong_index)
    assert page.quiz.wrong == 1 and page.feedback_timer.isActive()
    assert shown[wrong_index].property("result") == "wrong"
    assert "is incorrect" in page.feedback_label.text() or "Incorrect:" in page.feedback_label.text()
    page.feedback_timer.stop()
    page._advance()
    assert page.quiz.answered == 1 and page.feedback_label.text() == ""
    page.toggle_pause()
    assert page.play_stack.currentIndex() == 1 and page.quiz.paused
    page.toggle_pause()
    assert page.play_stack.currentIndex() == 0
    page.skip_button.click()
    assert page.quiz.answered == 2
    # The rest right: the category runs out after four questions, so the round ends early.
    while page.quiz.state is State.PLAYING:
        page._answer(page.quiz.current.options.index(page.quiz.current.correct))
        page.feedback_timer.stop()
        page._advance()
    assert page.screens.currentIndex() == 2 and not page.tick_timer.isActive()
    assert page.results_category.text() == "PS1" and page.again_button.text().endswith("Retry")
    assert page.trophy_label.text() == "Score saved." and len(store.scores) == 1
    assert not page.perfect_label.isVisible()
    page.again_button.click()
    assert page.screens.currentIndex() == 1 and page.quiz.round == 1
    page.show_categories()
    assert page.screens.currentIndex() == 0 and page.quiz.state is State.SELECTING


def test_a_perfect_quick_quiz_and_the_mute_setting(qapp, tmp_path, questions):
    store = ScoreStore(tmp_path / "scores.json")
    settings = QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope, "t", "t2")
    page = QuizPage(store, settings, questions, Music(tmp_path / "no-music.ogg"))
    page.show()
    assert not page.muted and page.mute_button.text() == "Music On"
    page.mute_button.click()
    assert page.muted and page.mute_button.text() == "Music Off"
    assert page.mute_button.line.text() == "No music during a round."
    page.start(QUICK)
    while page.quiz.state is State.PLAYING:
        page._answer(page.quiz.current.options.index(page.quiz.current.correct))
        page.feedback_timer.stop()
        page._advance()
    assert page.perfect_label.isVisible() and page.trophy_label.text() == "Quick quiz: nothing saved."
    assert not page.review_label.isVisible() and store.scores == [] and store.trophies == []
    page.start(ALL)
    while page.quiz.state is State.PLAYING:
        page._answer(page.quiz.current.options.index(page.quiz.current.correct))
        page.feedback_timer.stop()
        page._advance()
    assert page.again_button.text().endswith("Next round") and page.trophy_label.text().startswith("Trophy earned")
    assert page.star_label.isVisible() and len(store.trophies) == 1
    page.again_button.click()
    assert page.quiz.round == 2 and page.round_value.text() == "2"


def test_the_scores_page_shows_the_store(window, tmp_path, monkeypatch):
    from playstation_quiz.quiz import Result
    window.store.add(Result("PS2", 120, 2, 15, 15, 15, 0, 30, True), "2026-10-15T09:00:00")
    window.open("scores")
    html = window.pages["scores"].view.toPlainText()
    assert "Best score: 120" in html and "Perfect" in html and "PS2" in html
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    window.pages["scores"].clear_button.click()
    assert window.store.best() == 0 and "No scores yet" in window.pages["scores"].view.toPlainText()


def test_version_is_the_single_source():
    assert (ROOT / "VERSION").read_text(encoding="utf-8").strip() == __version__ == INFO.version


def test_icons_are_beside_the_package():
    assert LOGO_PATH.is_file() and LOGO_PATH.name == f"{APP_ID}.webp"
    assert (ROOT / "images" / f"{APP_ID}-128.png").is_file()
