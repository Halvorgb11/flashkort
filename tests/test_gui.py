"""Røyktester for grensesnittet: klikker seg gjennom appen uten å vise vinduer."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # ingen vinduer på skjermen; må settes før Qt starter

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from flashkort.add_card_dialog import AddCardDialog
from flashkort.main_window import MainWindow
from flashkort.storage import Storage


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qapp):
    storage = Storage(":memory:")
    window = MainWindow(storage)
    window.show()
    # Snarveier (Mellomrom/Esc) virker bare i det aktive vinduet. Når du bruker
    # appen, er det alltid aktivt; i testmiljøet må vi aktivere det selv.
    window.activateWindow()
    assert QTest.qWaitForWindowActive(window)
    yield window
    window.close()
    storage.close()


def deck_rows(window: MainWindow) -> list[str]:
    return [window.deck_list.item(i).text() for i in range(window.deck_list.count())]


def test_empty_start(window):
    assert deck_rows(window) == []
    assert window.empty_hint.isVisible()
    assert not window.study_button.isEnabled()


def test_add_cards_through_the_dialog(window):
    deck = window.storage.create_deck("Spansk")
    window.refresh_decks()

    dialog = AddCardDialog(window.storage, window.storage.decks(), deck.id, parent=window)
    for front, back in [("hund", "perro"), ("katt", "gato")]:
        dialog.front_edit.setPlainText(front)
        dialog.back_edit.setPlainText(back)
        dialog.add_card()
    assert dialog.front_edit.toPlainText() == ""  # feltene tømmes, klare for neste kort
    assert "2 kort" in dialog.status.text()
    dialog.close()

    window.refresh_decks()
    assert deck_rows(window) == ["Spansk   (2 kort)"]


def test_study_round_with_keyboard(window):
    deck = window.storage.create_deck("Spansk")
    window.storage.add_card(deck.id, "hund", "perro")
    window.storage.add_card(deck.id, "katt", "gato")
    window.refresh_decks()

    window.study_selected_deck()
    view = window.study_view
    assert window.pages.currentWidget() is view
    assert view.progress_label.text() == "Kunne: 0 av 2"
    assert view.back_label.text() == ""  # svaret er skjult
    assert view.show_answer_button.isVisible() and not view.knew_button.isVisible()

    QTest.keyClick(view, Qt.Key.Key_Right)  # → før svaret vises skal ikke gjøre noe
    assert view.progress_label.text() == "Kunne: 0 av 2"

    missed = view.front_label.text()
    QTest.keyClick(view, Qt.Key.Key_Space)  # vis svar
    answers = {"hund": "perro", "katt": "gato"}
    assert view.back_label.text() == answers[missed]
    assert view.knew_button.isVisible() and not view.show_answer_button.isVisible()

    QTest.keyClick(view, Qt.Key.Key_Left)  # kunne ikke → kortet kommer igjen
    assert view.progress_label.text() == "Kunne: 0 av 2"
    assert view.front_label.text() != missed
    assert not view.repeat_label.isVisible()

    QTest.keyClick(view, Qt.Key.Key_Space)
    QTest.keyClick(view, Qt.Key.Key_Right)  # kunne
    assert view.progress_label.text() == "Kunne: 1 av 2"
    assert view.front_label.text() == missed  # det bommede kortet er tilbake
    assert view.repeat_label.isVisible()

    QTest.keyClick(view, Qt.Key.Key_Space)
    QTest.keyClick(view, Qt.Key.Key_Right)
    assert view.front_label.text() == "Ferdig!"
    assert view.back_label.text() == "Du kunne 1 av 2 kort på første forsøk."
    assert view.again_button.isVisible()

    QTest.keyClick(view, Qt.Key.Key_Space)  # øv igjen
    assert view.progress_label.text() == "Kunne: 0 av 2"

    QTest.keyClick(view, Qt.Key.Key_Escape)  # tilbake til listen
    assert window.pages.currentIndex() == 0


def test_space_on_the_deck_list_does_not_drive_the_hidden_study_view(window):
    deck = window.storage.create_deck("Spansk")
    window.storage.add_card(deck.id, "hund", "perro")
    window.refresh_decks()
    window.study_selected_deck()
    QTest.keyClick(window.study_view, Qt.Key.Key_Escape)

    QTest.keyClick(window.deck_list, Qt.Key.Key_Space)
    assert window.study_view.back_label.text() == ""  # Mellomrom traff ikke øvingsvisningen
