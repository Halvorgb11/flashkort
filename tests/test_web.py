"""Tester for nettsider (fase 4) mot en lokal HTTP-server på localhost. Ingen går ut på nett."""


import pytest
from helpers import ARTICLE

from flashkort.importing.sources import load_web
from flashkort.importing.web import WebError, clean_html, fetch, normalize_url, page_sections, page_title


def test_normalize_url():
    assert normalize_url("no.wikipedia.org/wiki/Celle") == "https://no.wikipedia.org/wiki/Celle"
    assert normalize_url("  https://example.com  ") == "https://example.com"
    assert normalize_url("hund") is None
    assert normalize_url("to ord.no") is None
    assert normalize_url("ftp://example.com") is None


def test_clean_html_skips_menus_and_footer():
    content = clean_html(ARTICLE)
    assert "Forside" not in content and "CC BY-SA" not in content and "Del denne siden" not in content
    assert page_title(ARTICLE) == "Celle – Wikipedia"
    assert page_sections(ARTICLE) == (
        "# Celle\n\nEn celle er den minste levende enheten.",
        "## Organeller\n\nMitokondriene er cellens kraftverk.",
    )


WIKIPEDIA = """<html><body><main id="content"><h1>Celle</h1>
<div id="p-lang-btn"><ul><li>Afrikaans</li><li>Alemannisch</li></ul></div>
<div id="mw-content-text"><div class="mw-parser-output">
<div class="hatnote">For andre betydninger, se Celle (andre betydninger).</div>
<h2>Historie<span class="mw-editsection">[rediger | rediger kilde]</span></h2>
<p>Robert Hooke observerte celler i 1665.<sup class="reference">[2]</sup><br>Han brukte kork.
<p>Cellene er <i>små</i> &amp; mange.
<div class="navbox"><a>Biologi</a> · <a>Kjemi</a></div>
<ol class="references"><li>Hooke, Micrographia (1665)</li></ol>
<h2>Eksterne lenker</h2><ul><li>Cells på Commons</li></ul>
</div></div><div id="catlinks">Kategorier: Biologi</div></main></body></html>"""


def test_clean_html_keeps_only_the_wikipedia_article():
    assert page_sections(WIKIPEDIA) == (
        "## Historie\n\nRobert Hooke observerte celler i 1665.\nHan brukte kork.\n\nCellene er små & mange.",
    )


def test_clean_html_without_main_uses_body():
    assert page_sections("<html><body><nav>Meny</nav><h1>Tittel</h1><p>Tekst</p></body></html>") == (
        "# Tittel\n\nTekst",
    )


def test_fetch_html_page(server):
    page = fetch(f"{server}/celle")
    assert page.title == "Celle – Wikipedia"
    assert page.sections[1].startswith("## Organeller")
    source = load_web(page)
    assert (source.kind, source.origin, source.title) == ("web", f"{server}/celle", "Celle – Wikipedia")
    assert "kraftverk" in source.parts[0].text
    assert source.summary == f"{page.words} ord"


def test_fetch_uses_the_page_charset(server):
    page = fetch(f"{server}/latin1")
    assert page.title == "Øl" and "Brød og øl" in page.sections[0]


def test_pdf_address_is_downloaded_and_read_as_pdf(server):
    page = fetch(f"{server}/notater.pdf")
    assert page.pdf_path is not None and page.pdf_path.read_bytes().startswith(b"%PDF")
    source = load_web(page)
    assert source.kind == "pdf" and source.origin == f"{server}/notater.pdf"
    assert source.summary.startswith("3 sider")


def test_fetch_errors(server):
    with pytest.raises(WebError, match="feil 404"):
        fetch(f"{server}/finnes-ikke")
    with pytest.raises(WebError, match="«image/png»"):
        fetch(f"{server}/bilde.png")
    with pytest.raises(WebError, match="Fikk ikke hentet siden"):
        fetch("http://127.0.0.1:9/")  # port 9 («discard») svarer ikke
