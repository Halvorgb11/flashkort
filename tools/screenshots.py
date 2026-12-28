"""Skjermbilder av appen med eksempeldata, uten synlige vinduer. Nyttig når du
justerer temaet: du ser alle skjermene og dialogene på én gang.

    uv run python tools/screenshots.py            # vanlig skjerm
    uv run python tools/screenshots.py --retina   # Retina (dobbel oppløsning)

Bildene havner i build/skjermbilder/vanlig/ eller .../retina/ (holdes utenfor git).
Den ekte databasen røres ikke.

Med QT_QPA_PLATFORM=cocoa foran kommandoen tegnes vinduene på den ekte skjermen
(de blinker forbi), med macOS sin egen tekstmotor.
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

RETINA = "--retina" in sys.argv
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if RETINA:
    os.environ["QT_SCALE_FACTOR"] = "2"  # må settes før Qt starter

from docx import Document as WordFile
from pypdf import PdfWriter
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox, QWidget

from flashkort import dialogs, theme
from flashkort.add_card_dialog import AddCardDialog
from flashkort.deck_editor_dialog import DeckEditorDialog
from flashkort.edit_card_dialog import EditCardDialog
from flashkort.import_dialog import WORKING, ImportDialog
from flashkort.importing.generator import Generation
from flashkort.importing.model import CardDraft
from flashkort.importing.sources import load_web
from flashkort.importing.web import WebPage, page_sections, page_title
from flashkort.main_window import MainWindow
from flashkort.storage import Storage

BUILD = Path(__file__).resolve().parent.parent / "build" / "skjermbilder"
OUT = BUILD  # settes i main() når vi vet hva slags skjerm det er

BOTANY = [("Løvetann", "Taraxacum officinale"), ("Blåbær", "Vaccinium myrtillus"), ("Gran", "Picea abies"),
          ("Furu", "Pinus sylvestris"), ("Bjørk", "Betula pubescens"), ("Hvitveis", "Anemone nemorosa"),
          ("Rogn", "Sorbus aucuparia"), ("Tyttebær", "Vaccinium vitis-idaea"), ("Liljekonvall", "Convallaria majalis"),
          ("Reinrose", "Dryas octopetala"), ("Røsslyng", "Calluna vulgaris"), ("Prestekrage", "Leucanthemum vulgare"),
          ("Ørevier", "Salix aurita"), ("Kvitkløver", "Trifolium repens")]


def demo_storage() -> Storage:
    """Fire kortstokker, en streak på 5 dager (lengste 12) og noen «kunne ikke»-kort."""
    s = Storage(":memory:")
    botany = s.create_deck("Botanikk – latinske navn")
    cards = [s.add_card(botany.id, f, b) for f, b in BOTANY]
    s.add_card(botany.id, "Gullris", "Solidago virgaurea\n(kurvplantefamilien)")
    elements = s.create_deck("Grunnstoffer")
    element_cards = [s.add_card(elements.id, f"Grunnstoff {i}", f"Symbol {i}") for i in range(24)]
    spansk = s.create_deck("Spansk")
    spansk_cards = [s.add_card(spansk.id, f"ord {i}", f"palabra {i}") for i in range(40)]
    stars = s.create_deck("Stjernebilder")
    for i in range(8):
        s.add_card(stars.id, f"stjernebilde {i}", f"constelación {i}")
    now = datetime.now()
    for days_ago in [*range(0, 5), *range(9, 21)]:
        for c in element_cards[:12]:
            s.record_answer(c.id, knew=True, first_in_round=True, when=now - timedelta(days=days_ago, hours=1))
    for c in cards[3:6] + spansk_cards[:5]:
        s.record_answer(c.id, knew=False, first_in_round=True, when=now)
    return s


def shoot(widget: QWidget, name: str) -> None:
    widget.show()
    QApplication.processEvents()
    widget.grab().save(str(OUT / f"{name}.png"))


def main() -> None:
    global OUT
    app = QApplication([])
    theme.apply(app)
    OUT = BUILD / ("retina" if app.devicePixelRatio() > 1 else "vanlig")
    OUT.mkdir(parents=True, exist_ok=True)
    storage = demo_storage()
    window = MainWindow(storage)
    window.show()
    window.activateWindow()
    QTest.qWaitForWindowActive(window)
    botany = next(d for d in storage.decks() if d.name.startswith("Botanikk"))
    window.refresh_decks(select_id=botany.id)
    shoot(window, "1_hovedvindu")

    # Øvingen: alltid samme kort, så bildene kan sammenlignes
    window.study_selected_deck()
    view = window.study_view
    while view.session.current.front != "Løvetann":
        view.session._queue.rotate(-1)
    view.session.known = 5
    view.show_question()
    shoot(window, "2_sporsmal")
    view.show_answer()
    shoot(window, "3_svar")
    view.session._missed_ids.add(view.session.current.id)  # «bommet tidligere i runden»
    view.show_question()
    shoot(window, "4_bommet_for")
    view.session._queue.clear()
    view.session.known = view.session.total
    view.show_question()
    shoot(window, "5_ferdig")

    add = AddCardDialog(storage, storage.decks(), botany.id, parent=window)
    add.front_edit.setPlainText("Hestehov")
    add.status.setText("Lagt til i «Botanikk – latinske navn» (16 kort).")
    shoot(add, "6_legg_til_kort")
    add.close()

    card = storage.cards(botany.id)[0]
    edit = EditCardDialog(storage, card, parent=window)
    shoot(edit, "7_rediger_kort")
    edit.close()

    editor = DeckEditorDialog(storage, botany, parent=window)
    shoot(editor, "8_rediger_kortstokk")
    editor._card = None  # ikke spør om å lagre når den lukkes
    editor.close()

    box = dialogs._box(window, "Slett kort", "Vil du slette kortet «Løvetann»?", "seal_question")
    box.setDefaultButton(box.addButton("Avbryt", QMessageBox.ButtonRole.RejectRole))
    box.addButton("Slett", QMessageBox.ButtonRole.AcceptRole)
    shoot(box, "9_sporsmalsboks")
    box.close()

    ask = QInputDialog(window)
    ask.setWindowTitle("Ny kortstokk")
    ask.setLabelText("Navn på kortstokken:")
    ask.setOkButtonText("Lag kortstokk")
    ask.setCancelButtonText("Avbryt")
    ask.setTextValue("Fugler")
    shoot(ask, "10_ny_kortstokk")
    ask.close()

    spansk = next(d for d in storage.decks() if d.name == "Spansk")
    read_in = ImportDialog(storage, spansk.id, parent=window)
    read_in.text_edit.setPlainText(
        "ord 1 – palabra 1\nhund – perro\nkatt – gato\nfugl – pájaro\nhus – casa\n"
        "bil – coche\nlang setning – una frase muy larga\nque sigue\neple – manzana\nKATT – el gato"
    )
    shoot(read_in, "11_les_inn")
    read_in.next_step()
    shoot(read_in, "12_les_inn_gjennomgang")
    read_in.close()

    # PDF med Claude: en eksempel-PDF, og falske forslag i stedet for et ekte kall (koster ingenting)
    writer = PdfWriter()
    for _ in range(34):
        writer.add_blank_page(width=595, height=842)
    writer.add_metadata({"/Title": "Cellebiologi"})
    pdf_path = OUT / "cellebiologi.pdf"
    with open(pdf_path, "wb") as file:
        writer.write(file)
    pdf = ImportDialog(storage, spansk.id, parent=window)
    pdf.choose_file(pdf_path)
    shoot(pdf, "13_pdf_valgt")
    pdf.pages.setCurrentIndex(WORKING)
    pdf.progress_bar.setRange(0, 2)
    pdf.progress_bar.setValue(1)
    pdf.progress_label.setText("Del 2 av 2: side 21–34 …")
    shoot(pdf, "14_claude_jobber")
    suggestions = [
        ("Hva kalles cellens kraftverk?", "Mitokondriene", "Mitokondriene er cellens kraftverk", 3),
        ("Hva lager ribosomene?", "Proteiner", "Ribosomene lager proteiner", 5),
        ("Hva omgir cellen?", "Cellemembranen", "Cellemembranen omgir cellen", 2),
        ("Hvor ligger arvestoffet i en eukaryot celle?", "I cellekjernen", "Arvestoffet ligger i kjernen", 7),
        ("Hva er fotosyntese?", "Planter lager sukker av CO2 og vann ved hjelp av lys",
         "Fotosyntesen skjer i kloroplastene", 22),
    ]
    pdf._on_generated(Generation(
        [CardDraft(f, b, source_excerpt=e, page=page) for f, b, e, page in suggestions],
        deck_name="Cellebiologi", input_tokens=98_000, output_tokens=2_400,
    ))
    shoot(pdf, "15_pdf_gjennomgang")
    pdf.close()

    # Word: en gloseliste i en tabell blir kort uten Claude
    word_file = WordFile()
    word_file.add_heading("Spanske gloser", level=0)
    word_file.add_paragraph("Ord fra kapittel 3: dyr og mat.")
    glossary = [("Norsk", "Spansk"), ("ku", "la vaca"), ("hest", "el caballo"), ("brød", "el pan"),
                ("ost", "el queso"), ("vann", "el agua")]
    table = word_file.add_table(rows=len(glossary), cols=2)
    for row, (a, b) in zip(table.rows, glossary):
        row.cells[0].text, row.cells[1].text = a, b
    word_path = OUT / "gloser.docx"
    word_file.save(word_path)
    word = ImportDialog(storage, spansk.id, parent=window)
    word.choose_file(word_path)
    shoot(word, "16_word_valgt")
    word.next_step()
    shoot(word, "17_word_gjennomgang")
    word.close()

    # Nettside: en side laget her (skriptet går ikke ut på nett)
    html = ("<html><head><title>Celle – Wikipedia</title></head><body><nav>Meny</nav><main>"
            "<h1>Celle</h1><p>En celle er den minste levende enheten.</p>"
            + "".join(f"<h2>Avsnitt {n}</h2><p>{'Mitokondriene er cellens kraftverk. ' * 40}</p>" for n in range(8))
            + "</main></body></html>")
    page = WebPage("https://no.wikipedia.org/wiki/Celle_(biologi)", page_title(html), sections=page_sections(html))
    web = ImportDialog(storage, spansk.id, parent=window)
    web.url_edit.setText(page.url)
    web._show_source(load_web(page), "")
    shoot(web, "18_nettside")
    web.close()

    QTimer.singleShot(0, app.quit)
    print(f"Ferdig: {OUT}")


if __name__ == "__main__":
    main()
