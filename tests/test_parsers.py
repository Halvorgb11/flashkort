"""Tester for de faste reglene i «Les inn» (importing/parsers.py)."""

import pytest

from flashkort.importing.parsers import Format, parse


def pairs(result):
    return [(d.front, d.back) for d in result.drafts]


@pytest.mark.parametrize("separator", ["\t", " – ", " - ", " = ", ";", " -> ", ","])
def test_one_line_per_card_with_guessed_separator(separator):
    result = parse(f"hund{separator}perro\nkatt{separator}gato\n\nfugl{separator}pájaro\n")
    assert pairs(result) == [("hund", "perro"), ("katt", "gato"), ("fugl", "pájaro")]
    assert (result.format, result.separator) == (Format.LINES, separator)


def test_hyphen_inside_words_is_not_a_separator():
    result = parse("e-post – correo electrónico\nfem-tall – número cinco")
    assert pairs(result) == [("e-post", "correo electrónico"), ("fem-tall", "número cinco")]


def test_only_first_separator_splits():
    assert pairs(parse("tid: klokka 12:30\nsted: Oslo")) == [("tid", "klokka 12:30"), ("sted", "Oslo")]


def test_csv_with_quotes_header_and_extra_columns():
    text = 'forside,bakside,tagger\n"hund, liten",perrito,dyr\nkatt,gato,dyr\n'
    assert pairs(parse(text)) == [("hund, liten", "perrito"), ("katt", "gato")]


def test_line_without_separator_becomes_draft_without_back():
    result = parse("hund – perro\nkatt – gato\nbare tekst")
    assert pairs(result)[-1] == ("bare tekst", "")  # ryddingen merker den «Mangler tekst»


def test_two_lines_without_blank_line_are_not_one_block():
    result = parse("katt – gato\nfugl")
    assert result.format is Format.LINES
    assert pairs(result) == [("katt", "gato"), ("fugl", "")]


def test_markdown_bullets_and_bold_are_removed():
    text = "- **mitokondrie** – cellens kraftverk\n- **ribosom** – lager proteiner\n1. **kjerne** – styrer cellen"
    assert pairs(parse(text)) == [
        ("mitokondrie", "cellens kraftverk"),
        ("ribosom", "lager proteiner"),
        ("kjerne", "styrer cellen"),
    ]


def test_blocks_separated_by_blank_lines():
    text = "Fotosyntese\nPlanter lager sukker av CO2 og vann\nved hjelp av lys.\n\nCelleånding\nSukker brytes ned til energi."
    result = parse(text)
    assert result.format is Format.BLOCKS
    assert pairs(result) == [
        ("Fotosyntese", "Planter lager sukker av CO2 og vann\nved hjelp av lys."),
        ("Celleånding", "Sukker brytes ned til energi."),
    ]


def test_question_and_answer():
    text = "Q: Hva er hovedstaden i Norge?\nA: Oslo\n\nSpørsmål: Hvor høy er Galdhøpiggen?\nSvar: 2469 moh.\nden høyeste i Norge"
    result = parse(text)
    assert result.format is Format.QA
    assert pairs(result) == [
        ("Hva er hovedstaden i Norge?", "Oslo"),
        ("Hvor høy er Galdhøpiggen?", "2469 moh.\nden høyeste i Norge"),
    ]


def test_anki_export_with_header_and_html():
    text = "#separator:tab\n#html:true\nhund\tel <b>perro</b>\nkatt\tel gato<br>(hankjønn)\n"
    assert pairs(parse(text)) == [("hund", "el perro"), ("katt", "el gato\n(hankjønn)")]


def test_chosen_format_and_separator_override_the_guess():
    text = "a = b\nc = d"
    result = parse(text, Format.LINES, separator=";")
    assert pairs(result) == [("a = b", ""), ("c = d", "")]
    assert result.describe() == "én linje per kort, skilt med semikolon (;)"


def test_windows_line_endings_and_empty_text():
    assert pairs(parse("hund – perro\r\nkatt – gato\r\n")) == [("hund", "perro"), ("katt", "gato")]
    assert parse("").drafts == []
    assert parse("   \n\n ").drafts == []
