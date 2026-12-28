"""Hjelpere som flere testfiler bruker: lager PDF-, Word- og bildefiler, og en testartikkel."""

import io

from docx import Document as WordFile
from PIL import Image
from pypdf import PdfWriter


def make_pdf(path, pages: int, title: str = ""):
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=200)
    if title:
        writer.add_metadata({"/Title": title})
    with open(path, "wb") as file:
        writer.write(file)
    return path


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


def png(width: int, height: int, mode: str = "RGB") -> bytes:
    buffer = io.BytesIO()
    Image.new(mode, (width, height), "white").save(buffer, format="PNG")
    return buffer.getvalue()


ARTICLE = """<!doctype html><html><head><title>Celle – Wikipedia</title></head><body>
<nav><a href="/">Forside</a> <a href="/tilfeldig">Tilfeldig artikkel</a></nav>
<main><h1>Celle</h1><p>En <b>celle</b> er den minste levende enheten.</p>
<h2>Organeller</h2><p>Mitokondriene er cellens kraftverk.</p>
<aside>Del denne siden</aside></main>
<footer>Teksten er tilgjengelig under CC BY-SA</footer></body></html>"""
