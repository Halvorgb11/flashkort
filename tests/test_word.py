"""Tester for Word (fase 3), med ekte .docx-filer laget med python-docx.

Kontrakttesten (`test_docxreader_contract`) sjekker det flashkort bruker fra
docxreader. Endres docxreader så dette knekker, feiler den her først.
"""

import pytest
from docx import Document as WordFile
from docxreader.readers import load_document

from flashkort.importing import pipeline
from flashkort.importing.cleanup import clean
from flashkort.importing.model import CardDraft, Document, Status
from flashkort.importing.word import WordError, read_word, table_drafts


def make_docx(path):
    doc = WordFile()
    doc.add_heading("Celler", level=0)  # stilen «Tittel»
    doc.add_paragraph("Alle levende organismer er bygd opp av celler.")
    doc.add_heading("Organeller", level=1)
    doc.add_paragraph("Mitokondriene er cellens kraftverk.")
    doc.add_paragraph("Ribosomene lager proteiner.")
    doc.add_heading("Gloser", level=1)
    table = doc.add_table(rows=4, cols=2)
    merged = table.rows[1].cells[0].merge(table.rows[1].cells[1])  # sammenslått mellomtittel over begge kolonnene
    merged.text = "Dyr"
    for index, (a, b) in [(0, ("Norsk", "Latin")), (2, ("celle | kammer", "cella")),
                          (3, ("kjerne", "nucleus\n(flertall: nuclei)"))]:
        table.rows[index].cells[0].text, table.rows[index].cells[1].text = a, b
    one_column = doc.add_table(rows=2, cols=1)
    one_column.rows[0].cells[0].text, one_column.rows[1].cells[0].text = "Bare", "én kolonne"
    three = doc.add_table(rows=2, cols=3)
    for row, cells in zip(three.rows, [("Begrep", "Forklaring", "Side"), ("DNA", "arvestoff", "12")]):
        for cell, text in zip(row.cells, cells):
            cell.text = text
    doc.save(path)
    return path


def test_docxreader_contract(tmp_path):
    """Det flashkort bruker fra docxreader: overskriftsnivåer, markdown og rå tabellceller."""
    blocks, _meta = load_document(str(make_docx(tmp_path / "celler.docx")))
    headings = [(b.heading_level, b.heading_text) for b in blocks if b.heading_level]
    assert headings == [(1, "Celler"), (2, "Organeller"), (2, "Gloser")]  # Tittel = 1, Overskrift 1 = 2
    table = next(b for b in blocks if b.is_table)
    assert table.rows[2] == ["celle | kammer", "cella"]  # | og linjeskift er urørt i cellene
    assert table.rows[3] == ["kjerne", "nucleus\n(flertall: nuclei)"]
    assert table.rows[1] == ["Dyr", "Dyr"]  # sammenslått celle kommer to ganger
    assert all(b.markdown for b in blocks)


def test_read_word(tmp_path):
    word = read_word(make_docx(tmp_path / "celler.docx"))
    assert word.title == "Celler"
    assert [s.split("\n")[0] for s in word.sections] == ["# Celler", "## Organeller", "## Gloser"]
    assert "kraftverk" in word.sections[1]
    assert len(word.tables) == 3
    assert word.words > 20


def test_title_falls_back_to_file_name(tmp_path):
    doc = WordFile()
    doc.add_paragraph("Bare tekst, ingen overskrift.")
    doc.save(tmp_path / "notater.docx")
    assert read_word(tmp_path / "notater.docx").title == "notater"


def test_table_drafts(tmp_path):
    drafts = table_drafts(read_word(make_docx(tmp_path / "celler.docx")).tables)
    assert [(d.front, d.back, d.likely_header) for d in drafts] == [
        ("Norsk", "Latin", True),  # første rad: trolig overskrift
        ("celle | kammer", "cella", False),  # «Dyr»-raden (sammenslått) er hoppet over
        ("kjerne", "nucleus\n(flertall: nuclei)", False),
        ("Begrep", "Forklaring", True),  # tre kolonner: de to første brukes
        ("DNA", "arvestoff", False),
    ]  # tabellen med én kolonne gir ingen kort


def test_header_row_is_unchecked_by_cleanup():
    result = clean([CardDraft("Norsk", "Latin", likely_header=True), CardDraft("celle", "cella")], [])
    assert [(d.status, d.keep) for d in result] == [(Status.HEADER, False), (Status.NEW, True)]


def test_broken_word_file(tmp_path):
    path = tmp_path / "ødelagt.docx"
    path.write_bytes(b"ikke en word-fil")
    with pytest.raises(WordError, match="Kunne ikke lese Word-filen"):
        read_word(path)


def test_pack_sections_keeps_chapters_together():
    sections = ("# A\n" + "a" * 20, "## B\n" + "b" * 20, "## C\n" + "c" * 20, "## D\n" + "d" * 70)
    parts = pipeline.pack_sections(sections, max_chars=60)
    assert parts[0] == sections[0] + "\n\n" + sections[1]  # A og B får plass sammen
    assert parts[1] == sections[2]  # C hadde ikke plass i samme bit
    assert all(len(p) <= 60 for p in parts[2:]) and "".join(parts[2:]).replace("\n", "") == sections[3].replace("\n", "")


def test_parts_of_word_document_use_sections():
    parts = pipeline.parts_of(Document(kind="file", sections=("# Tittel\ntekst", "## Kapittel\nmer")))
    assert [p.text for p in parts] == ["# Tittel\ntekst\n\n## Kapittel\nmer"]
