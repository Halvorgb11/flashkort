"""Røyktester for grensesnittet: klikker seg gjennom appen uten å vise vinduer."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # ingen vinduer på skjermen; må settes før Qt starter

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from flashkort import dialogs
from flashkort.add_card_dialog import AddCardDialog
from flashkort.deck_editor_dialog import DeckEditorDialog
from flashkort.edit_card_dialog import EditCardDialog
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
    """Erstatter spørsmålsboksene (`dialogs.ask` og `QMessageBox.warning`) med et
    fast svar, og husker titlene. Bruk: `answer_dialogs.reply = False` for «nei»."""

    class Answers:
        reply = True  # True = trykk ja-knappen («Slett», «Lagre» …)
        asked: list[str] = []

    answers = Answers()
    answers.asked = []

    def fake_ask(parent, title, text, **kwargs):
        answers.asked.append(title)
        return answers.reply

    monkeypatch.setattr(dialogs, "ask", fake_ask)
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
    answer_dialogs.reply = True  # «Lagre»
    dialog.table.selectRow(2)
    assert answer_dialogs.asked == ["Ulagrede endringer"]
    assert window.storage.cards(spansk.id)[0].back == "el perro"
    assert dialog.front_edit.toPlainText() == "fugl"  # nytt kort i feltene


def test_closing_with_unsaved_changes_can_discard(window, spansk, answer_dialogs):
    dialog = DeckEditorDialog(window.storage, spansk, parent=window)
    dialog.back_edit.setPlainText("noe feil")
    answer_dialogs.reply = False  # «Forkast»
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
    answer_dialogs.reply = False  # «Avbryt»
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


# --- «Kunne ikke» ---


def answer_all(view, knew_by_front: dict[str, bool]) -> None:
    """Svar på kortene som vises til runden er ferdig. Kort som ikke står i
    `knew_by_front`, og kort som kommer igjen, besvares med «Kunne»."""
    while not view.session.done:
        front = view.front_label.text()
        knew = True if view.session.current_was_missed else knew_by_front.get(front, True)
        QTest.keyClick(view, Qt.Key.Key_Space)
        QTest.keyClick(view, Qt.Key.Key_Right if knew else Qt.Key.Key_Left)


def test_missed_cards_are_marked_and_can_be_studied_alone(window, spansk):
    assert not window.study_missed_button.isEnabled()  # ingen merket ennå

    window.study_selected_deck()
    answer_all(window.study_view, {"hund": False, "fugl": False})
    QTest.keyClick(window.study_view, Qt.Key.Key_Escape)

    assert deck_rows(window) == ["Spansk   (3 kort, 2 kunne ikke)"]
    assert window.study_missed_button.isEnabled()
    assert window.study_missed_button.text() == "Øv på kunne ikke (2)"

    window.study_missed_button.click()
    view = window.study_view
    assert view.deck_label.text() == "Spansk  ·  bare kunne ikke"
    assert view.session.total == 2
    answer_all(view, {"hund": True, "fugl": False})  # kan hund nå, men ikke fugl
    QTest.keyClick(view, Qt.Key.Key_Escape)
    assert deck_rows(window) == ["Spansk   (3 kort, 1 kunne ikke)"]


def test_practice_missed_after_round(window, spansk):
    window.study_selected_deck()
    view = window.study_view
    answer_all(view, {"katt": False})
    assert view.practice_missed_button.isVisible()
    assert view.practice_missed_button.text() == "Øv på de du bommet på (1)"

    QTest.keyClick(view, Qt.Key.Key_B)
    assert view.deck_label.text() == "Spansk  ·  de du bommet på"
    assert view.session.total == 1
    assert view.front_label.text() == "katt"

    answer_all(view, {})  # kunne alt
    assert not view.practice_missed_button.isVisible()  # ingen bom denne gangen
    QTest.keyClick(view, Qt.Key.Key_B)  # gjør ingenting
    assert view.front_label.text() == "Ferdig!"


def test_double_click_studies_the_whole_deck(window, spansk):
    window.storage.record_answer(window.storage.cards(spansk.id)[0].id, knew=False, first_in_round=True)
    window.refresh_decks()
    window.deck_list.itemActivated.emit(window.deck_list.currentItem())  # som dobbeltklikk/Enter
    assert window.study_view.session.total == 3  # alle kortene, ikke bare de merkede
    assert window.study_view.deck_label.text() == "Spansk"


# --- Redigere kort midt i en runde ---


@pytest.fixture
def edit_dialog_answers(monkeypatch):
    """Erstatter EditCardDialog.exec: fyller inn `answers.new_back` og trykker
    «Lagre», eller trykker «Avbryt» hvis `new_back` er None."""

    class Answers:
        new_back: str | None = None

    answers = Answers()

    def fake_exec(dialog):
        if answers.new_back is None:
            dialog.reject()
        else:
            dialog.back_edit.setPlainText(answers.new_back)
            dialog.save()
        return dialog.result()

    monkeypatch.setattr(EditCardDialog, "exec", fake_exec)
    return answers


def test_edit_card_during_round(window, spansk, edit_dialog_answers):
    window.study_selected_deck()
    view = window.study_view
    assert view.edit_button.isVisible()
    front = view.front_label.text()
    QTest.keyClick(view, Qt.Key.Key_Space)  # vis svar

    edit_dialog_answers.new_back = "rettet svar"
    QTest.keyClick(view, Qt.Key.Key_R)
    assert view.back_label.text() == "rettet svar"  # vises med en gang
    assert view.front_label.text() == front
    assert view.progress_label.text() == "Kunne: 0 av 3"  # runden går videre der den var
    saved = {c.front: c.back for c in window.storage.cards(spansk.id)}
    assert saved[front] == "rettet svar"

    # Rettelsen gjelder også når kortet kommer igjen i en ny runde.
    QTest.keyClick(view, Qt.Key.Key_Left)  # kunne ikke
    answer_all(view, {})
    assert not view.edit_button.isVisible()  # ingen kort å rette når runden er ferdig
    QTest.keyClick(view, Qt.Key.Key_B)
    QTest.keyClick(view, Qt.Key.Key_Space)
    assert view.back_label.text() == "rettet svar"


def test_cancel_edit_changes_nothing(window, spansk, edit_dialog_answers):
    window.study_selected_deck()
    view = window.study_view
    front = view.front_label.text()
    edit_dialog_answers.new_back = None  # Avbryt
    QTest.keyClick(view, Qt.Key.Key_R)
    assert view.front_label.text() == front
    assert view.back_label.text() == ""  # svaret er fortsatt skjult
    assert [c.back for c in window.storage.cards(spansk.id)] == ["perro", "gato", "pájaro"]


def test_edit_dialog_refuses_empty_side(window, spansk, answer_dialogs):
    card = window.storage.cards(spansk.id)[0]
    dialog = EditCardDialog(window.storage, card, parent=window)
    dialog.front_edit.setPlainText("  ")
    dialog.save()
    assert answer_dialogs.asked == ["Kunne ikke lagre kortet"]
    assert dialog.result() == 0  # ikke lukket som «Lagre»
    assert dialog.card == card


# --- Statistikk ---


def test_stats_bar_updates_after_round(window, spansk):
    bar = window.stats_bar
    assert (bar.streak.text(), bar.practiced.text(), bar.created.text(), bar.now.text()) == (
        "0 dager", "0", "3", "3")

    window.study_selected_deck()
    answer_all(window.study_view, {"hund": False})
    QTest.keyClick(window.study_view, Qt.Key.Key_Escape)

    assert bar.streak.text() == "1 dag"  # øvd i dag
    assert bar.longest.text() == "1 dag"
    assert bar.practiced.text() == "3"  # hund telles én gang, selv om den kom igjen
    assert bar.streak_caption.text() == "Streak"


def test_stats_bar_warns_when_streak_is_at_risk(window, spansk):
    from datetime import datetime, timedelta

    card = window.storage.cards(spansk.id)[0]
    window.storage.record_answer(card.id, knew=True, first_in_round=True,
                                 when=datetime.now() - timedelta(days=1))
    window.refresh_decks()
    assert window.stats_bar.streak.text() == "1 dag"
    assert window.stats_bar.streak_caption.text() == "Streak · øv i dag!"
