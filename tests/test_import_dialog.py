"""GUI-tester for veiviseren «Les inn» (uten synlige vinduer)."""

import pytest
from PySide6.QtCore import Qt
from docx import Document as WordFile
from test_claude_import import make_pdf
from test_word import make_docx

from flashkort import dialogs
from flashkort.import_dialog import BACK, KEEP, NEW_DECK, PAGE, REVIEW, SOURCE, STATUS, ImportDialog
from flashkort.importing.generator import Amount, Generation, GeneratorError, Options
from flashkort.importing.model import CardDraft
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
    dialog.next_step()
    assert dialog.pages.currentIndex() == REVIEW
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
    dialog.next_step()
    dialog.table.item(1, KEEP).setCheckState(Qt.CheckState.Unchecked)
    assert dialog.summary_label.text() == "1 av 2 kort er huket av."
    assert dialog.save_button.text() == "Legg til 1 kort"
    dialog.save()
    assert [c.front for c in storage.cards(spansk.id)] == ["hund", "katt"]


def test_fixing_a_card_in_the_table_checks_it(storage, spansk):
    dialog = ImportDialog(storage, selected_deck_id=spansk.id)
    dialog.text_edit.setPlainText("katt – gato\nfugl")  # fugl mangler bakside
    dialog.next_step()
    assert statuses(dialog) == ["Ny", "Mangler tekst"]
    assert dialog.table.item(1, KEEP).checkState() == Qt.CheckState.Unchecked

    dialog.table.item(1, BACK).setText("pájaro ¶ (fugl)")  # ¶ = linjeskift, som i «Rediger»
    assert statuses(dialog) == ["Ny", "Ny"]
    assert dialog.table.item(1, KEEP).checkState() == Qt.CheckState.Checked
    assert dialog.drafts[1].back == "pájaro\n(fugl)"


def test_switching_deck_updates_duplicates(storage, spansk):
    dialog = ImportDialog(storage, selected_deck_id=spansk.id)
    dialog.text_edit.setPlainText("hund – perro")
    dialog.next_step()
    assert statuses(dialog) == ["Finnes allerede"]
    dialog.deck_box.setCurrentIndex(dialog.deck_box.findData(NEW_DECK))
    assert statuses(dialog) == ["Ny"]  # en ny kortstokk har ingen duplikater


def test_new_deck_needs_a_name(storage):
    dialog = ImportDialog(storage)  # ingen kortstokker: «Ny kortstokk …» er valgt
    dialog.text_edit.setPlainText("Q: Hovedstaden i Norge?\nA: Oslo")
    dialog.next_step()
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
    dialog.next_step()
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
        dialog.next_step()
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


# --- PDF og Claude (fase 2), med en falsk kortlager ---


class FakeGenerator:
    """Lager ett kort per del, med side og kildeutdrag, uten å spørre Claude."""

    def __init__(self, error=None):
        self.error = error
        self.options = None

    def generate(self, part, options):
        self.options = options
        if self.error:
            raise self.error
        return Generation(
            [CardDraft(f"Spørsmål fra side {part.first_page}", "Svar", source_excerpt="Ordrett sitat",
                       page=part.first_page if part.pdf is not None else None)],  # som den ekte: tekst har ingen sider
            deck_name="Cellebiologi", input_tokens=5000, output_tokens=800,
        )


def run_generation(qapp, dialog):
    """Starter Claude-steget og venter til bakgrunnstråden er ferdig."""
    dialog.next_step()
    thread = dialog.thread
    assert thread is not None
    assert thread.wait(5000)
    qapp.processEvents()  # leverer signalene fra tråden


@pytest.fixture
def pdf(tmp_path):
    return make_pdf(tmp_path / "celler.pdf", 25, title="Celler")


def test_choosing_a_pdf_switches_to_claude_and_shows_estimate(storage, pdf):
    dialog = ImportDialog(storage)
    dialog.choose_file(pdf)
    assert dialog.method_box.currentData() == "claude" and not dialog.method_box.isEnabled()
    assert "celler.pdf" in dialog.file_label.text() and "25 sider" in dialog.file_label.text()
    assert dialog.found_label.text().startswith("Claude leser 25 sider i 2 deler. Anslått kostnad: ca.")
    assert dialog.next_button.text() == "Lag kortforslag"
    dialog.remove_file()
    assert dialog.method_box.isEnabled() and dialog.source_stack.currentWidget() is dialog.text_edit


def test_pdf_flow_creates_new_deck_with_suggested_name(qapp, storage, spansk, pdf):
    dialog = ImportDialog(storage, selected_deck_id=spansk.id)
    dialog.generator = FakeGenerator()
    dialog.choose_file(pdf)
    dialog.amount_box.setCurrentIndex(dialog.amount_box.findData(Amount.MANY))
    dialog.language_box.setCurrentText("engelsk")
    run_generation(qapp, dialog)

    assert dialog.pages.currentIndex() == REVIEW
    assert dialog.generator.options == Options(amount=Amount.MANY, language="engelsk", focus="")
    assert dialog.deck_box.currentData() is NEW_DECK  # en PDF er som regel et nytt tema
    assert dialog.new_name_edit.text() == "Cellebiologi"
    assert [dialog.table.item(r, PAGE).text() for r in range(2)] == ["1", "21"]
    assert not dialog.table.isColumnHidden(PAGE)
    assert "Ordrett sitat" in dialog.table.item(0, BACK).toolTip()
    assert dialog.cost_label.text().startswith("Claude brukte 11 600 tokens")

    dialog.save()
    deck = dialog.saved_deck
    assert deck.name == "Cellebiologi" and deck.card_count == 2
    [record] = storage.imports()
    assert (record.kind, record.method, record.title) == ("file", "claude-haiku-5-5", "Celler")
    assert (record.input_tokens, record.output_tokens) == (10000, 1600)


def test_pasted_text_can_go_to_claude(qapp, storage):
    dialog = ImportDialog(storage)
    dialog.generator = FakeGenerator()
    dialog.text_edit.setPlainText("Mitokondriene er cellens kraftverk.")
    dialog.method_box.setCurrentIndex(dialog.method_box.findData("claude"))
    assert dialog.found_label.text() == "Claude leser teksten. Anslått kostnad: under 1 øre."
    run_generation(qapp, dialog)
    assert dialog.pages.currentIndex() == REVIEW
    assert dialog.table.isColumnHidden(PAGE)  # tekst har ingen sider
    assert dialog.source.kind == "paste" and dialog.source.method == "claude-haiku-5-5"


def test_claude_error_is_shown_and_dialog_goes_back(qapp, storage, pdf, monkeypatch):
    warnings = []
    monkeypatch.setattr(dialogs, "warn", lambda parent, title, text: warnings.append(text))
    dialog = ImportDialog(storage)
    dialog.generator = FakeGenerator(error=GeneratorError("Får ikke kontakt med Claude."))
    dialog.choose_file(pdf)
    run_generation(qapp, dialog)
    assert warnings == ["Får ikke kontakt med Claude."]
    assert dialog.pages.currentIndex() == SOURCE
    assert dialog.thread is None


def test_broken_pdf_shows_a_warning(storage, tmp_path, monkeypatch):
    warnings = []
    monkeypatch.setattr(dialogs, "warn", lambda parent, title, text: warnings.append(text))
    broken = tmp_path / "ødelagt.pdf"
    broken.write_bytes(b"ikke en pdf")
    dialog = ImportDialog(storage)
    dialog.choose_file(broken)
    assert "Kunne ikke lese PDF-en" in warnings[0]
    assert dialog.file_path is None


# --- Word (fase 3) ---


@pytest.fixture
def docx(tmp_path):
    return make_docx(tmp_path / "celler.docx")


def test_word_tables_become_cards_without_claude(storage, spansk, docx):
    dialog = ImportDialog(storage, selected_deck_id=spansk.id)
    dialog.choose_file(docx)
    assert dialog.method_box.currentData() == "rules" and dialog.method_box.isEnabled()
    assert dialog.rules_options.isHidden()  # format og skilletegn gjelder bare innlimt tekst
    assert dialog.found_label.text() == "Fant 5 kort i tabeller med to kolonner."
    assert "3 tabeller" in dialog.file_label.text()

    dialog.next_step()
    assert dialog.deck_box.currentData() is NEW_DECK and dialog.new_name_edit.text() == "Celler"
    assert statuses(dialog) == ["Overskrift?", "Ny", "Ny", "Overskrift?", "Ny"]
    dialog.save()
    assert sorted(c.front for c in storage.cards(dialog.saved_deck.id)) == ["DNA", "celle | kammer", "kjerne"]
    [record] = storage.imports()
    assert (record.kind, record.method, record.title) == ("file", "rules", "Celler")


def test_word_text_can_go_to_claude(qapp, storage, docx):
    dialog = ImportDialog(storage)
    dialog.generator = FakeGenerator()
    dialog.choose_file(docx)
    dialog.method_box.setCurrentIndex(dialog.method_box.findData("claude"))
    assert dialog.found_label.text().startswith("Claude leser dokumentet. Anslått kostnad:")
    assert "## Organeller" in dialog.parts[0].text  # teksten med overskrifter, ikke tabellene alene
    run_generation(qapp, dialog)
    assert dialog.pages.currentIndex() == REVIEW
    assert dialog.new_name_edit.text() == "Cellebiologi"  # navnet Claude foreslo
    assert dialog.source.title == "Celler" and dialog.source.method == "claude-haiku-5-5"


def test_word_without_tables_starts_with_claude(storage, tmp_path):
    doc = WordFile()
    doc.add_paragraph("Fotosyntese skjer i kloroplastene.")
    doc.save(tmp_path / "notat.docx")
    dialog = ImportDialog(storage)
    dialog.choose_file(tmp_path / "notat.docx")
    assert dialog.method_box.currentData() == "claude"
    dialog.method_box.setCurrentIndex(dialog.method_box.findData("rules"))
    assert dialog.found_label.text().startswith("Fant ingen tabeller med to kolonner")
    assert not dialog.next_button.isEnabled()


def test_unsupported_file_type(storage, tmp_path, monkeypatch):
    warnings = []
    monkeypatch.setattr(dialogs, "warn", lambda parent, title, text: warnings.append(text))
    (tmp_path / "notat.txt").write_text("hei")
    dialog = ImportDialog(storage)
    dialog.choose_file(tmp_path / "notat.txt")
    assert warnings == ["Velg en PDF eller et Word-dokument (.docx)."]
    assert dialog.file_path is None
