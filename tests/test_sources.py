"""Tester for kildene i fase 4: tekstfiler, bilder, PowerPoint og Excel (uten nett)."""

import io

import pytest
from helpers import png
from openpyxl import Workbook
from PIL import Image
from pptx import Presentation
from pptx.util import Inches

from flashkort.importing import pipeline
from flashkort.importing.generator import ClaudeGenerator, Options, Part, _content
from flashkort.importing.images import MAX_SIDE, TOKENS_PER_IMAGE, ImageError, prepare_image
from flashkort.importing.sources import SUPPORTED, SourceError, load_file, read_text_file

# --- Tekstfiler ---


def test_text_file_in_utf8_and_windows_1252(tmp_path):
    (tmp_path / "utf8.txt").write_bytes("﻿hund – perro\nøl – cerveza".encode())  # med BOM, som fra Excel
    (tmp_path / "gammel.csv").write_bytes("øl;cerveza".encode("cp1252"))
    assert read_text_file(tmp_path / "utf8.txt") == "hund – perro\nøl – cerveza"
    assert read_text_file(tmp_path / "gammel.csv") == "øl;cerveza"


def test_text_file_source_goes_to_the_text_field(tmp_path):
    path = tmp_path / "gloser.tsv"
    path.write_text("hund\tperro\n", encoding="utf-8")
    source = load_file(path)
    assert (source.kind, source.title, source.text, source.parts) == ("text", "gloser", "hund\tperro\n", ())


# --- Bilder ---


def test_small_image_is_sent_as_it_is():
    data = png(800, 600)
    image = prepare_image(data)
    assert (image.data, image.media_type, image.width, image.height) == (data, "image/png", 800, 600)


def test_large_image_is_scaled_down():
    image = prepare_image(png(4032, 3024))
    with Image.open(io.BytesIO(image.data)) as result:
        assert result.size == (MAX_SIDE, round(3024 * MAX_SIDE / 4032))
    assert image.media_type == "image/jpeg"
    assert (image.width, image.height) == (4032, 3024)  # størrelsen på originalen, til visning


def test_large_image_with_transparency_stays_png():
    image = prepare_image(png(3000, 1000, mode="RGBA"))
    assert image.media_type == "image/png"


def test_phone_photo_is_turned_the_right_way():
    buffer = io.BytesIO()
    exif = Image.Exif()
    exif[0x0112] = 6  # «roter 90° med klokka» – slik mange mobiler lagrer stående bilder
    Image.new("RGB", (400, 200), "white").save(buffer, format="JPEG", exif=exif)
    image = prepare_image(buffer.getvalue())
    with Image.open(io.BytesIO(image.data)) as result:
        assert result.size == (200, 400)


def test_broken_image():
    with pytest.raises(ImageError, match="Kunne ikke lese bildet"):
        prepare_image(b"ikke et bilde")


def test_image_source_and_request(tmp_path):
    path = tmp_path / "side.png"
    path.write_bytes(png(800, 600))
    source = load_file(path)
    assert source.kind == "image" and source.summary.startswith("800 × 600 piksler")
    [part] = source.parts
    assert part.describe() == "bildet"
    image, text = _content(part, Options())
    assert image["type"] == "image" and image["source"]["media_type"] == "image/png"
    assert "Lag flashkort fra dette bildet" in text["text"]
    assert pipeline.estimate([part]).input_tokens == pipeline.PROMPT_TOKENS + TOKENS_PER_IMAGE


def test_image_page_number_is_none():
    assert ClaudeGenerator._page(3, Part(image=b"x", media_type="image/png")) is None


# --- PowerPoint og Excel (via docxreader) ---


def test_powerpoint_slides_and_tables(tmp_path):
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[1])  # tittel og innhold
    slide.shapes.title.text = "Celler"
    slide.placeholders[1].text = "Mitokondriene er cellens kraftverk."
    slide = deck.slides.add_slide(deck.slide_layouts[5])  # bare tittel
    slide.shapes.title.text = "Gloser"
    table = slide.shapes.add_table(3, 2, Inches(1), Inches(2), Inches(6), Inches(2)).table
    for row, (a, b) in enumerate([("Norsk", "Latin"), ("celle", "cella"), ("kjerne", "nucleus")]):
        table.cell(row, 0).text, table.cell(row, 1).text = a, b
    path = tmp_path / "forelesning.pptx"
    deck.save(path)

    source = load_file(path)
    assert source.kind == "office"
    assert "kraftverk" in source.parts[0].text and "Lysbilde" in source.parts[0].text
    assert [(d.front, d.back, d.likely_header) for d in source.table_cards] == [
        ("Norsk", "Latin", True), ("celle", "cella", False), ("kjerne", "nucleus", False)]


def test_excel_sheet_with_two_columns(tmp_path):
    book = Workbook()
    sheet = book.active
    sheet.title = "Gloser"
    for row in [("Norsk", "Spansk"), ("hund", "perro"), ("katt", "gato")]:
        sheet.append(row)
    path = tmp_path / "gloser.xlsx"
    book.save(path)

    source = load_file(path)
    assert source.kind == "office" and source.title == "gloser"
    # Uten «Rad»-kolonnen som tekstversjonen fra docxreader har
    assert [(d.front, d.back, d.likely_header) for d in source.table_cards] == [
        ("Norsk", "Spansk", True), ("hund", "perro", False), ("katt", "gato", False)]


def test_unsupported_and_missing_files(tmp_path):
    (tmp_path / "arkiv.zip").write_bytes(b"PK")
    with pytest.raises(SourceError, match="Filtypen støttes ikke"):
        load_file(tmp_path / "arkiv.zip")
    with pytest.raises(SourceError, match="Kunne ikke åpne filen"):
        load_file(tmp_path / "finnes_ikke.pdf")
    assert {".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".md", ".csv", ".tsv", ".png", ".jpg"} <= set(SUPPORTED)
