"""GUI-tester for veiviseren «Les inn» (uten synlige vinduer)."""

import pytest
from PySide6.QtCore import Qt

from flashkort import dialogs
from flashkort.import_dialog import BACK, KEEP, NEW_DECK, STATUS, ImportDialog
from flashkort.main_window import MainWindow
from flashkort.storage import Storage


@pytest.fixture
def storage(qapp):
    s = Storage(":memory:")
    yield s
    s.close()


@pytest.fixture
def spansk(storage):
    deck = storage.create_deck("Spansk")
    storage.add_card(deck.id, "hund", "perro")
    return deck


def statuses(dialog):
    return [dialog.table.item(r, STATUS).text() for r in range(dialog.table.rowCount())]


def test_pasted_text_is_counted(storage):
    dialog = ImportDialog(storage)
    assert not dialog.next_button.isEnabled()
    dialog.text_edit.setPlainText("hund – perro\nkatt – gato")
    assert dialog.found_label.text() == "Fant 2 kort: én linje per kort, skilt med tankestrek ( – )."
    assert dialog.next_button.isEnabled()


def test_review_unchecks_duplicates_and_saves_the_rest(storage, spansk):
    dialog = ImportDialog(storage, selected_deck_id=spansk.id)
    dialog.text_edit.setPlainText("hund – perro\nkatt – gato\nfugl – pájaro")
    dialog.show_review()
    assert dialog.pages.currentIndex() == 1
    assert statuses(dialog) == ["Finnes allerede", "Ny", "Ny"]
    assert dialog.save_button.text() == "Legg til 2 kort"

    dialog.save()
    assert dialog.result() == dialog.DialogCode.Accepted
    assert dialog.saved_deck.id == spansk.id
    assert [c.front for c in storage.cards(spansk.id)] == ["hund", "katt", "fugl"]
    [record] = storage.imports()
    assert (record.kind, record.method, record.card_count) == ("paste", "rules", 2)


def test_unchecking_a_row_leaves_it_out(storage, spansk):
    dialog = ImportDialog(storage, selected_deck_id=spansk.id)
    dialog.text_edit.setPlainText("katt – gato\nfugl – pájaro")
    dialog.show_review()
    dialog.table.item(1, KEEP).setCheckState(Qt.CheckState.Unchecked)
    assert dialog.summary_label.text() == "1 av 2 kort er huket av."
    assert dialog.save_button.text() == "Legg til 1 kort"
    dialog.save()
    assert [c.front for c in storage.cards(spansk.id)] == ["hund", "katt"]


def test_fixing_a_card_in_the_table_checks_it(storage, spansk):
    dialog = ImportDialog(storage, selected_deck_id=spansk.id)
    dialog.text_edit.setPlainText("katt – gato\nfugl")  # fugl mangler bakside
    dialog.show_review()
    assert statuses(dialog) == ["Ny", "Mangler tekst"]
    assert dialog.table.item(1, KEEP).checkState() == Qt.CheckState.Unchecked

    dialog.table.item(1, BACK).setText("pájaro ¶ (fugl)")  # ¶ = linjeskift, som i «Rediger»
    assert statuses(dialog) == ["Ny", "Ny"]
    assert dialog.table.item(1, KEEP).checkState() == Qt.CheckState.Checked
    assert dialog.drafts[1].back == "pájaro\n(fugl)"


def test_switching_deck_updates_duplicates(storage, spansk):
    dialog = ImportDialog(storage, selected_deck_id=spansk.id)
    dialog.text_edit.setPlainText("hund – perro")
    dialog.show_review()
    assert statuses(dialog) == ["Finnes allerede"]
    dialog.deck_box.setCurrentIndex(dialog.deck_box.findData(NEW_DECK))
    assert statuses(dialog) == ["Ny"]  # en ny kortstokk har ingen duplikater


def test_new_deck_needs_a_name(storage):
    dialog = ImportDialog(storage)  # ingen kortstokker: «Ny kortstokk …» er valgt
    dialog.text_edit.setPlainText("Q: Hovedstaden i Norge?\nA: Oslo")
    dialog.show_review()
    assert dialog.deck_box.currentData() is NEW_DECK
    assert not dialog.save_button.isEnabled()
    dialog.new_name_edit.setText("Geografi")
    assert dialog.save_button.isEnabled()
    dialog.save()
    assert [d.name for d in storage.decks()] == ["Geografi"]
    assert dialog.saved_deck.name == "Geografi"


def test_taken_name_shows_a_warning_and_keeps_the_dialog_open(storage, spansk, monkeypatch):
    warnings = []
    monkeypatch.setattr(dialogs, "warn", lambda parent, title, text: warnings.append(text))
    dialog = ImportDialog(storage)
    dialog.text_edit.setPlainText("katt – gato")
    dialog.show_review()
    dialog.deck_box.setCurrentIndex(dialog.deck_box.findData(NEW_DECK))
    dialog.new_name_edit.setText("spansk")
    dialog.save()
    assert "finnes allerede" in warnings[0]
    assert dialog.saved_deck is None
    assert len(storage.cards(spansk.id)) == 1


def test_main_window_selects_the_deck_after_reading_in(storage, spansk, monkeypatch):
    storage.create_deck("Tysk")

    def fake_exec(dialog):  # brukeren limer inn, går videre og lagrer i en ny stokk
        dialog.text_edit.setPlainText("rot – rød\nblau – blå")
        dialog.show_review()
        dialog.deck_box.setCurrentIndex(dialog.deck_box.findData(NEW_DECK))
        dialog.new_name_edit.setText("Farger")
        dialog.save()
        return dialog.result()

    monkeypatch.setattr(ImportDialog, "exec", fake_exec)
    window = MainWindow(storage)
    window.read_in()
    assert window.selected_deck().name == "Farger"
    assert window.selected_deck().card_count == 2
    window.close()
