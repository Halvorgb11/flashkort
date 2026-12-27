"""Tester for PDF og kortforslag med Claude (fase 2). Ingen av dem kaller API-et:
kortlageren får en falsk klient, og PDF-ene lages i testen."""

import base64
import math
import subprocess
from types import SimpleNamespace

import anthropic
import httpx2
import pytest
from pydantic import ValidationError
from pypdf import PdfWriter

from flashkort.importing import apikey, pipeline
from flashkort.importing.generator import (
    MODEL,
    Amount,
    ClaudeGenerator,
    Generation,
    GeneratorError,
    Options,
    Part,
    _Answer,
    _Card,
)
from flashkort.importing.model import CardDraft, Document
from flashkort.importing.pdf import PdfError, read_pdf, split_pdf


def make_pdf(path, pages: int, title: str = ""):
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=200)
    if title:
        writer.add_metadata({"/Title": title})
    with open(path, "wb") as file:
        writer.write(file)
    return path


# --- Nøkkelen ---


def test_api_key_from_environment_wins(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", " sk-fra-miljøet ")
    assert apikey.api_key() == "sk-fra-miljøet"


def test_api_key_from_keychain(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, stdout="sk-fra-nøkkelringen\n", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert apikey.api_key() == "sk-fra-nøkkelringen"
    assert calls[0][:2] == ["security", "find-generic-password"]
    assert ["-s", "flashkort", "-a", "anthropic-api-key"] == calls[0][2:6]


def test_missing_key_explains_how_to_add_it(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(subprocess, "run", lambda args, **kw: subprocess.CompletedProcess(args, 44, "", "not found"))
    with pytest.raises(apikey.MissingApiKey, match="security add-generic-password -s flashkort"):
        apikey.api_key()


# --- PDF ---


def test_read_pdf_title_and_pages(tmp_path):
    assert read_pdf(make_pdf(tmp_path / "celler.pdf", 3, title="Cellebiologi")) == ("Cellebiologi", 3)
    assert read_pdf(make_pdf(tmp_path / "uten_tittel.pdf", 1)) == ("uten_tittel", 1)  # filnavnet


def test_small_pdf_is_sent_as_it_is(tmp_path):
    path = make_pdf(tmp_path / "liten.pdf", 5)
    [part] = split_pdf(path)
    assert (part.first_page, part.last_page, part.data) == (1, 5, path.read_bytes())


def test_large_pdf_is_split_into_parts(tmp_path):
    parts = split_pdf(make_pdf(tmp_path / "stor.pdf", 45), pages_per_part=20)
    assert [(p.first_page, p.last_page) for p in parts] == [(1, 20), (21, 40), (41, 45)]
    assert all(p.data.startswith(b"%PDF") for p in parts)


def test_part_that_is_too_big_is_halved(tmp_path):
    # En tom side er ca. 430 byte, to sider ca. 550 og fire ca. 790 (målt med pypdf 7.4).
    parts = split_pdf(make_pdf(tmp_path / "tung.pdf", 4), pages_per_part=4, max_bytes=500)
    assert [(p.first_page, p.last_page) for p in parts] == [(1, 1), (2, 2), (3, 3), (4, 4)]
    with pytest.raises(PdfError, match="Side 1 er for stor"):
        split_pdf(make_pdf(tmp_path / "tung.pdf", 4), pages_per_part=4, max_bytes=100)


def test_broken_pdf_gives_readable_error(tmp_path):
    path = tmp_path / "ødelagt.pdf"
    path.write_bytes(b"dette er ikke en pdf")
    with pytest.raises(PdfError, match="Kunne ikke lese PDF-en"):
        read_pdf(path)


# --- Kortlageren (falsk klient) ---


class FakeMessages:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.calls = response, error, []

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.response


def fake_client(response=None, error=None):
    return SimpleNamespace(messages=FakeMessages(response, error))


def answer(cards, deck_name="Celler", stop_reason="end_turn"):
    return SimpleNamespace(
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=1000, output_tokens=200),
        parsed_output=_Answer(deck_name=deck_name, cards=cards) if cards is not None else None,
    )


def test_generate_from_pdf_part():
    client = fake_client(answer([_Card(front="Hva lager ribosomer?", back="Proteiner",
                                       source_excerpt="Ribosomene lager proteiner", page=2)]))
    part = Part(pdf=b"%PDF-1.7 ...", first_page=21, last_page=40)
    result = ClaudeGenerator(client).generate(part, Options(amount=Amount.FEW, language="engelsk", focus="organeller"))

    assert result.drafts == [CardDraft("Hva lager ribosomer?", "Proteiner", "Ribosomene lager proteiner", page=22)]
    assert (result.deck_name, result.input_tokens, result.output_tokens) == ("Celler", 1000, 200)

    call = client.messages.calls[0]
    assert call["model"] == MODEL == "claude-haiku-5-5"
    assert call["output_format"] is _Answer
    assert call["output_config"] == {"effort": "low"}
    document, text = call["messages"][0]["content"]
    assert document["type"] == "document" and document["source"]["media_type"] == "application/pdf"
    assert base64.standard_b64decode(document["source"]["data"]) == b"%PDF-1.7 ..."
    assert "bare de viktigste" in text["text"] and "engelsk" in text["text"] and "organeller" in text["text"]


def test_generate_from_text_puts_text_in_the_prompt():
    client = fake_client(answer([_Card(front="a", back="b", source_excerpt="", page=None)]))
    result = ClaudeGenerator(client).generate(Part(text="Fotosyntese er ..."), Options())
    [content] = client.messages.calls[0]["messages"][0]["content"]
    assert "<tekst>\nFotosyntese er ...\n</tekst>" in content["text"]
    assert result.drafts[0].page is None


def test_refusal_and_cut_off_answers_become_warnings():
    part = Part(pdf=b"%PDF", first_page=1, last_page=20)
    refused = ClaudeGenerator(fake_client(answer(None, stop_reason="refusal"))).generate(part, Options())
    assert refused.drafts == [] and "ville ikke" in refused.warnings[0] and "side 1–20" in refused.warnings[0]
    cut = ClaudeGenerator(fake_client(answer(None, stop_reason="max_tokens"))).generate(part, Options())
    assert "for langt" in cut.warnings[0]
    assert cut.input_tokens == 1000  # forbruket telles likevel


def test_answer_that_does_not_match_the_schema_becomes_a_warning():
    try:
        _Answer.model_validate({"deck_name": "x"})  # mangler cards
    except ValidationError as error:
        invalid = error
    result = ClaudeGenerator(fake_client(error=invalid)).generate(Part(text="x"), Options())
    assert result.drafts == [] and "kunne ikke leses" in result.warnings[0]


REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


@pytest.mark.parametrize("error, message", [
    (anthropic.AuthenticationError("nei", response=httpx2.Response(401, request=REQUEST), body=None), "avvist"),
    (anthropic.RateLimitError("vent", response=httpx2.Response(429, request=REQUEST), body=None), "For mange"),
    (anthropic.InternalServerError("ups", response=httpx2.Response(500, request=REQUEST), body=None), "500"),
    (anthropic.APIConnectionError(request=REQUEST), "nettet"),
])
def test_api_errors_get_norwegian_messages(error, message):
    with pytest.raises(GeneratorError, match=message):
        ClaudeGenerator(fake_client(error=error)).generate(Part(text="x"), Options())


def test_missing_key_is_a_generator_error(monkeypatch):
    def no_key():
        raise apikey.MissingApiKey("Fant ingen API-nøkkel")

    monkeypatch.setattr(apikey, "api_key", no_key)
    with pytest.raises(GeneratorError, match="Fant ingen API-nøkkel"):
        ClaudeGenerator().generate(Part(text="x"), Options())


# --- Rørledningen ---


def test_split_text_at_paragraphs():
    text = "a" * 30 + "\n\n" + "b" * 30 + "\n\n" + "c" * 10
    assert pipeline.split_text(text, max_chars=50) == ["a" * 30, "b" * 30 + "\n\n" + "c" * 10]
    assert pipeline.split_text("x" * 120, max_chars=50) == ["x" * 50, "x" * 50, "x" * 20]  # ett langt avsnitt


def test_parts_of_pdf_and_text(tmp_path):
    path = make_pdf(tmp_path / "stor.pdf", 25)
    parts = pipeline.parts_of(Document(kind="file", path=path))
    assert [(p.first_page, p.last_page) for p in parts] == [(1, 20), (21, 25)]
    assert pipeline.parts_of(Document(kind="paste", text="hei")) == [Part(text="hei")]


def test_estimate_and_cost():
    parts = [Part(pdf=b"x", first_page=1, last_page=20), Part(text="y" * 3000)]
    est = pipeline.estimate(parts)
    assert est.input_tokens == 2 * pipeline.PROMPT_TOKENS + 20 * 3000 + 1000
    assert est.output_tokens == math.ceil(est.input_tokens * pipeline.OUTPUT_SHARE)
    # 62 400 tokens inn og 15 600 ut: (62 400 × 0,10 + 15 600 × 0,50) / 1 000 000 = $0,014 = 14 øre
    assert pipeline.format_cost(est.cost_usd) == "ca. 15 øre"  # rundes opp
    assert pipeline.format_cost(0.0004) == "under 1 øre"
    assert pipeline.format_cost(0.15) == "ca. 1,50 kr"


class FakeGenerator:
    """Gir to kort per del, og husker hvilke deler den fikk."""

    def __init__(self):
        self.parts = []

    def generate(self, part, options):
        self.parts.append(part)
        n = len(self.parts)
        return Generation([CardDraft(f"spørsmål {n}a", "svar"), CardDraft(f"spørsmål {n}b", "svar")],
                          deck_name=f"navn {n}", input_tokens=100, output_tokens=10,
                          warnings=("advarsel",) if n == 2 else ())


def test_generate_combines_parts_and_reports_progress():
    parts = [Part(text="1"), Part(text="2"), Part(text="3")]
    progress = []
    result = pipeline.generate(parts, FakeGenerator(), Options(), on_progress=lambda n, total, p: progress.append((n, total)))
    assert progress == [(1, 3), (2, 3), (3, 3)]
    assert len(result.drafts) == 6
    assert result.deck_name == "navn 1"  # forslaget fra første del
    assert (result.input_tokens, result.output_tokens) == (300, 30)
    assert result.warnings == ("advarsel",)


def test_generate_can_be_stopped_between_parts():
    generator = FakeGenerator()
    result = pipeline.generate([Part(text="1"), Part(text="2"), Part(text="3")], generator, Options(),
                               should_stop=lambda: len(generator.parts) == 1)
    assert len(result.drafts) == 2  # det som alt var laget, beholdes
    assert result.warnings == ("Avbrutt etter 1 av 3 deler.",)
