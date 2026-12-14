"""Røyktester for grensesnittet: klikker seg gjennom appen uten å vise vinduer."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # ingen vinduer på skjermen; må settes før Qt starter

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from flashkort.add_card_dialog import AddCardDialog
from flashkort.deck_editor_dialog import DeckEditorDialog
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


# --- Redigering ---


@pytest.fixture
def answer_dialogs(monkeypatch):
    """Erstatter spørsmålsboksene (QMessageBox.question) med et fast svar, og
    husker spørsmålene. Bruk: `answer_dialogs.reply = QMessageBox.StandardButton.Yes`."""

    class Answers:
        reply = QMessageBox.StandardButton.Yes
        asked: list[str] = []

    answers = Answers()
    answers.asked = []

    def fake_question(parent, title, text, *args, **kwargs):
        answers.asked.append(title)
        return answers.reply

    monkeypatch.setattr(QMessageBox, "question", fake_question)
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, title, text: answers.asked.append(title))
    return answers


@pytest.fixture
def spansk(window):
    """Kortstokken «Spansk» med tre kort, valgt i hovedvinduet."""
    deck = window.storage.create_deck("Spansk")
    for front, back in [("hund", "perro"), ("katt", "gato"), ("fugl", "pájaro")]:
        window.storage.add_card(deck.id, front, back)
    window.refresh_decks()
    return window.selected_deck()


def table_rows(dialog: DeckEditorDialog) -> list[tuple[str, str]]:
    t = dialog.table
    return [(t.item(r, 0).text(), t.item(r, 1).text()) for r in range(t.rowCount())]


def test_editor_shows_cards_and_first_card_in_fields(window, spansk):
    dialog = DeckEditorDialog(window.storage, spansk, parent=window)
    assert table_rows(dialog) == [("hund", "perro"), ("katt", "gato"), ("fugl", "pájaro")]
    assert dialog.front_edit.toPlainText() == "hund"
    assert dialog.windowTitle() == "Rediger «Spansk»"


def test_edit_and_save_card(window, spansk, answer_dialogs):
    dialog = DeckEditorDialog(window.storage, spansk, parent=window)
    dialog.table.selectRow(1)
    dialog.back_edit.setPlainText("el gato\n(hankjønn)")
    assert dialog.has_unsaved_changes()
    assert dialog.save_card()
    assert not dialog.has_unsaved_changes()
    assert table_rows(dialog)[1] == ("katt", "el gato ↵ (hankjønn)")
    assert window.storage.cards(spansk.id)[1].back == "el gato\n(hankjønn)"
    assert answer_dialogs.asked == []  # ingen spørsmål underveis


def test_switching_card_with_unsaved_changes_asks_to_save(window, spansk, answer_dialogs):
    dialog = DeckEditorDialog(window.storage, spansk, parent=window)
    dialog.back_edit.setPlainText("el perro")
    answer_dialogs.reply = QMessageBox.StandardButton.Save
    dialog.table.selectRow(2)
    assert answer_dialogs.asked == ["Ulagrede endringer"]
    assert window.storage.cards(spansk.id)[0].back == "el perro"
    assert dialog.front_edit.toPlainText() == "fugl"  # nytt kort i feltene


def test_closing_with_unsaved_changes_can_discard(window, spansk, answer_dialogs):
    dialog = DeckEditorDialog(window.storage, spansk, parent=window)
    dialog.back_edit.setPlainText("noe feil")
    answer_dialogs.reply = QMessageBox.StandardButton.Discard
    dialog.reject()  # som Esc
    assert answer_dialogs.asked == ["Ulagrede endringer"]
    assert window.storage.cards(spansk.id)[0].back == "perro"  # urørt


def test_saving_empty_side_warns_and_keeps_old_card(window, spansk, answer_dialogs):
    dialog = DeckEditorDialog(window.storage, spansk, parent=window)
    dialog.front_edit.setPlainText("   ")
    assert not dialog.save_card()
    assert answer_dialogs.asked == ["Kunne ikke lagre kortet"]
    assert window.storage.cards(spansk.id)[0].front == "hund"


def test_delete_card(window, spansk, answer_dialogs):
    dialog = DeckEditorDialog(window.storage, spansk, parent=window)
    dialog.table.selectRow(0)
    dialog.delete_card()
    assert answer_dialogs.asked == ["Slett kort"]
    assert table_rows(dialog) == [("katt", "gato"), ("fugl", "pájaro")]
    assert dialog.front_edit.toPlainText() == "katt"  # neste kort er valgt
    assert [c.front for c in window.storage.cards(spansk.id)] == ["katt", "fugl"]


def test_delete_card_can_be_cancelled(window, spansk, answer_dialogs):
    dialog = DeckEditorDialog(window.storage, spansk, parent=window)
    answer_dialogs.reply = QMessageBox.StandardButton.No
    dialog.delete_card()
    assert len(table_rows(dialog)) == 3


def test_deleting_every_card_disables_the_fields(window, spansk, answer_dialogs):
    dialog = DeckEditorDialog(window.storage, spansk, parent=window)
    for _ in range(3):
        dialog.delete_card()
    assert table_rows(dialog) == []
    assert not dialog.card_box.isEnabled()
    assert dialog.front_edit.toPlainText() == ""


def test_rename_deck(window, spansk, answer_dialogs):
    window.storage.create_deck("Tysk")
    dialog = DeckEditorDialog(window.storage, spansk, parent=window)

    dialog.name_edit.setText("Tysk")  # tatt
    dialog.rename_deck()
    assert answer_dialogs.asked == ["Kunne ikke endre navnet"]
    assert dialog.name_edit.text() == "Spansk"  # satt tilbake

    dialog.name_edit.setText(" Spansk 1 ")
    dialog.rename_deck()
    assert dialog.windowTitle() == "Rediger «Spansk 1»"
    dialog.accept()
    window.refresh_decks()
    assert deck_rows(window) == ["Spansk 1   (3 kort)", "Tysk   (0 kort)"]


def test_delete_deck_from_main_window(window, spansk, answer_dialogs, monkeypatch):
    window.storage.create_deck("Tysk")
    window.refresh_decks(select_id=spansk.id)

    # Kjør dialogen uten å vente på klikk: «exec» sletter stokken med en gang.
    monkeypatch.setattr(DeckEditorDialog, "exec", lambda self: self.delete_deck())
    window.edit_deck()
    assert answer_dialogs.asked == ["Slett kortstokk"]
    assert deck_rows(window) == ["Tysk   (0 kort)"]
    assert window.selected_deck().name == "Tysk"
