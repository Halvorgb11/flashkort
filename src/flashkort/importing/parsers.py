"""Faste regler som gjør strukturert tekst om til kortforslag, uten nett.

Formatene (`Format`):
- LINES: én linje per kort, med et skilletegn mellom forside og bakside:
  «hund – perro», «hund\tperro», «hund;perro» … (også CSV/TSV og Anki-eksport)
- BLOCKS: blokker skilt med tom linje. Første linje er forsiden, resten er
  baksiden, så baksiden kan ha flere linjer.
- QA: «Q: …» / «A: …» (eller «Spørsmål: …» / «Svar: …») på hver sin linje.

`parse(text)` gjetter formatet og skilletegnet (`Format.AUTO`), men begge kan velges.
Punktlister («- », «* », «1. ») og fet skrift i Markdown («**begrep**») fjernes.
"""

import csv
import html
import re
from dataclasses import dataclass
from enum import Enum

from flashkort.importing.model import CardDraft


class Format(Enum):
    AUTO = "Automatisk"
    LINES = "Én linje per kort"
    BLOCKS = "Blokker skilt med tom linje"
    QA = "Spørsmål og svar (Q: / A:)"


# Skilletegn vi prøver, i rekkefølge ved likt antall treff. Bindestrek og tankestrek
# må ha mellomrom rundt, ellers ville ord som «e-post» blitt delt.
SEPARATORS = {
    "\t": "tabulator",
    " – ": "tankestrek ( – )",
    " — ": "lang tankestrek ( — )",
    " -> ": "pil ( -> )",
    " → ": "pil ( → )",
    " - ": "bindestrek ( - )",
    " = ": "likhetstegn ( = )",
    ";": "semikolon (;)",
    "|": "loddrett strek (|)",
    ":": "kolon (:)",
    ",": "komma (,)",
}
CSV_SEPARATORS = {"\t", ";", ",", "|"}  # her kan feltene stå i anførselstegn, som i CSV og Anki

# Anki-eksport begynner med linjer som «#separator:tab» og «#html:true».
ANKI_SEPARATORS = {"tab": "\t", "comma": ",", "semicolon": ";", "pipe": "|", "space": " "}
HEADER_WORDS = {"front", "back", "forside", "bakside", "question", "answer", "spørsmål", "svar", "term", "definition"}

BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
QUESTION = re.compile(r"^\s*(?:q|spørsmål|sp|s)\s*:\s*", re.IGNORECASE)
ANSWER = re.compile(r"^\s*(?:a|svar|sv)\s*:\s*", re.IGNORECASE)


@dataclass(frozen=True)
class ParseResult:
    drafts: list[CardDraft]
    format: Format  # formatet som ble brukt (aldri AUTO)
    separator: str = ""  # for LINES

    def describe(self) -> str:
        """F.eks. «én linje per kort, skilt med tankestrek ( – )», til veiviseren."""
        if self.format is Format.LINES:
            return f"én linje per kort, skilt med {SEPARATORS.get(self.separator, repr(self.separator))}"
        return self.format.value[0].lower() + self.format.value[1:]


def parse(text: str, fmt: Format = Format.AUTO, separator: str | None = None) -> ParseResult:
    """Gjør teksten om til kortforslag. `separator` gjelder bare for LINES."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text, anki = _strip_anki_header(text)
    if separator is None and "separator" in anki:
        separator = ANKI_SEPARATORS.get(anki["separator"], anki["separator"])
        fmt = Format.LINES if fmt is Format.AUTO else fmt

    if fmt is Format.AUTO:
        fmt, separator = _guess(text, separator)
    if fmt is Format.QA:
        result = ParseResult(_parse_qa(text), Format.QA)
    elif fmt is Format.BLOCKS:
        result = ParseResult(_parse_blocks(text), Format.BLOCKS)
    else:
        separator = separator or _best_separator(_lines(text))[0] or "\t"
        result = ParseResult(_parse_lines(text, separator), Format.LINES, separator)
    if anki.get("html") == "true":
        # Etter oppdelingen, så <br> inne i et felt ikke deler linjen i to.
        drafts = [CardDraft(_strip_html(d.front), _strip_html(d.back)) for d in result.drafts]
        result = ParseResult(drafts, result.format, result.separator)
    return result


# --- Gjetting ---


def _lines(text: str) -> list[str]:
    return [line for line in text.split("\n") if line.strip()]


def _best_separator(lines: list[str]) -> tuple[str, float]:
    """Skilletegnet som finnes i flest linjer, og hvor stor andel av linjene det er."""
    if not lines:
        return "", 0.0
    best, best_share = "", 0.0
    for sep in SEPARATORS:
        share = sum(sep in line for line in lines) / len(lines)
        if share > best_share:  # ved likt antall vinner den som står først i SEPARATORS
            best, best_share = sep, share
    return best, best_share


def _guess(text: str, separator: str | None) -> tuple[Format, str | None]:
    lines = _lines(text)
    questions = sum(bool(QUESTION.match(line)) for line in lines)
    answers = sum(bool(ANSWER.match(line)) for line in lines)
    if questions and answers and (questions + answers) >= 0.6 * len(lines):
        return Format.QA, None
    if separator:
        return Format.LINES, separator
    best, share = _best_separator(lines)
    blocks = [b for b in re.split(r"\n\s*\n", text.strip()) if b.strip()]
    multi_line_blocks = sum(len(_lines(b)) >= 2 for b in blocks)
    if share >= 0.6:
        return Format.LINES, best
    # Blokker krever minst to av dem, skilt av tomme linjer. Ellers ville to linjer der
    # bare den ene har skilletegn («katt – gato» og «fugl»), blitt ett kort.
    if len(blocks) >= 2 and multi_line_blocks >= 0.5 * len(blocks):
        return Format.BLOCKS, None
    return Format.LINES, best or "\t"


# --- Formatene ---


def _clean_side(text: str) -> str:
    text = BULLET.sub("", text, count=1)
    return text.replace("**", "").replace("__", "").strip()


def _parse_lines(text: str, separator: str) -> list[CardDraft]:
    lines = _lines(text)
    if separator in CSV_SEPARATORS:
        rows = list(csv.reader(lines, delimiter=separator))
    else:
        rows = [line.split(separator, 1) for line in lines]
    drafts = []
    for i, row in enumerate(rows):
        front = _clean_side(row[0]) if row else ""
        back = _clean_side(row[1]) if len(row) > 1 else ""  # flere kolonner (f.eks. tagger) ignoreres
        if i == 0 and front.casefold() in HEADER_WORDS and back.casefold() in HEADER_WORDS:
            continue  # overskriftsrad i CSV: «forside;bakside»
        drafts.append(CardDraft(front, back))
    return drafts


def _parse_blocks(text: str) -> list[CardDraft]:
    drafts = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = _lines(block)
        if lines:
            drafts.append(CardDraft(_clean_side(lines[0]), "\n".join(_clean_side(line) for line in lines[1:])))
    return drafts


def _parse_qa(text: str) -> list[CardDraft]:
    """«Q:» begynner et nytt kort. Linjer uten merke hører til siden over."""
    drafts: list[CardDraft] = []
    front: list[str] = []
    back: list[str] = []
    side = None
    for line in text.split("\n"):
        if QUESTION.match(line):
            if front:
                drafts.append(CardDraft("\n".join(front), "\n".join(back)))
            front, back = [QUESTION.sub("", line).strip()], []
            side = front
        elif ANSWER.match(line):
            back = [ANSWER.sub("", line).strip()]
            side = back
        elif line.strip() and side is not None:
            side.append(line.strip())
    if front:
        drafts.append(CardDraft("\n".join(front), "\n".join(back)))
    return [CardDraft(_clean_side(d.front), _clean_side(d.back)) for d in drafts]


# --- Anki ---


def _strip_anki_header(text: str) -> tuple[str, dict[str, str]]:
    """Fjerner Anki-linjene øverst («#separator:tab») og gir dem tilbake som en ordbok."""
    settings: dict[str, str] = {}
    lines = text.split("\n")
    while lines and re.match(r"^#\w+:", lines[0]):
        name, value = lines.pop(0)[1:].split(":", 1)
        settings[name.strip().lower()] = value.strip().lower()
    return "\n".join(lines), settings


def _strip_html(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    return html.unescape(re.sub(r"<[^>]+>", "", text))
