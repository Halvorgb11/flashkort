"""Rørledningen i «Les inn»: dokument → deler → kortforslag fra Claude → lagring.

- `parts_of(document)` deler et dokument i biter Claude kan lese (PDF-sider eller tekst).
- `estimate(parts, options)` anslår tokens og pris før noe sendes, uten nett.
- `generate(parts, generator, options, …)` sender delene én om gangen og slår svarene sammen.
- `save(…)` lagrer forslagene du har godkjent.

De faste reglene (`parsers.parse`) trenger ingen deler, og går rett til gjennomgangen.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass

from flashkort.importing.generator import PRICE_PER_MILLION, Generation, Options, Part
from flashkort.importing.images import TOKENS_PER_IMAGE
from flashkort.importing.model import CardDraft, Document, Status
from flashkort.importing.pdf import TOKENS_PER_PAGE, split_pdf
from flashkort.storage import Card, Deck, Import, Storage

MAX_TEXT_CHARS = 40_000  # tekst deles i biter på høyst så mange tegn (ca. 10 000–15 000 tokens)
PROMPT_TOKENS = 700  # systemprompt og instruksjoner, per forespørsel
OUTPUT_SHARE = 0.25  # anslag: svaret er omtrent en firedel så langt som det Claude leser
NOK_PER_USD = 10  # omtrentlig, bare til visning


def split_text(text: str, max_chars: int = MAX_TEXT_CHARS) -> list[str]:
    """Deler lang tekst ved avsnitt (tom linje), så ingen bit blir lengre enn max_chars."""
    parts: list[str] = []
    current = ""
    for paragraph in text.split("\n\n"):
        while len(paragraph) > max_chars:  # ett avsnitt som alene er for langt
            parts.append(paragraph[:max_chars])
            paragraph = paragraph[max_chars:]
        if current and len(current) + 2 + len(paragraph) > max_chars:
            parts.append(current)
            current = paragraph
        else:
            current = f"{current}\n\n{paragraph}" if current else paragraph
    if current.strip():
        parts.append(current)
    return [p.strip() for p in parts if p.strip()]


def pack_sections(sections: tuple[str, ...], max_chars: int = MAX_TEXT_CHARS) -> list[str]:
    """Slår sammen kapitler (tekst delt ved overskriftene) til biter på høyst max_chars,
    så en bit ikke slutter midt i et kapittel. Et kapittel som alene er for langt, deles ved avsnitt."""
    parts: list[str] = []
    current = ""
    for section in sections:
        if len(section) > max_chars:
            if current:
                parts.append(current)
                current = ""
            parts += split_text(section, max_chars)
        elif current and len(current) + 2 + len(section) > max_chars:
            parts.append(current)
            current = section
        else:
            current = f"{current}\n\n{section}" if current else section
    if current:
        parts.append(current)
    return parts


def parts_of(document: Document) -> list[Part]:
    """PDF-en i sidebiter, kapitlene (Word) eller teksten i biter. Gir PdfError for en PDF som ikke kan leses."""
    if document.path is not None:
        return [Part(pdf=p.data, first_page=p.first_page, last_page=p.last_page) for p in split_pdf(document.path)]
    if document.sections:
        return [Part(text=t) for t in pack_sections(document.sections)]
    return [Part(text=t) for t in split_text(document.text)]


@dataclass(frozen=True)
class Estimate:
    input_tokens: int
    output_tokens: int

    @property
    def cost_usd(self) -> float:
        price_in, price_out = PRICE_PER_MILLION
        return (self.input_tokens * price_in + self.output_tokens * price_out) / 1_000_000


def estimate(parts: list[Part]) -> Estimate:
    """Grovt anslag over tokens, uten å spørre API-et. Heller for høyt enn for lavt."""
    tokens = 0
    for part in parts:
        pages = part.last_page - part.first_page + 1 if part.pdf is not None else 0
        image = TOKENS_PER_IMAGE if part.image is not None else 0
        tokens += PROMPT_TOKENS + pages * TOKENS_PER_PAGE + image + len(part.text) // 3
    return Estimate(tokens, math.ceil(tokens * OUTPUT_SHARE))


def format_cost(usd: float) -> str:
    """«under 1 øre», «ca. 4 øre» eller «ca. 1,20 kr»."""
    ore = usd * NOK_PER_USD * 100
    if ore < 1:
        return "under 1 øre"
    if ore < 100:
        return f"ca. {math.ceil(ore)} øre"
    kroner = f"{ore / 100:.2f}".replace(".", ",")  # norsk desimalkomma
    return f"ca. {kroner} kr"


def generate(parts: list[Part], generator, options: Options,
             on_progress: Callable[[int, int, Part], None] | None = None,
             should_stop: Callable[[], bool] | None = None) -> Generation:
    """Sender delene én om gangen. `on_progress(nummer, antall, del)` kalles før hver del.
    `should_stop()` sjekkes mellom delene, så «Avbryt» beholder det som alt er laget.

    Feil som stopper alt (ingen nøkkel, ingen nett) kommer som GeneratorError.
    """
    drafts: list[CardDraft] = []
    deck_name, tokens_in, tokens_out, warnings = "", 0, 0, []
    for number, part in enumerate(parts, start=1):
        if should_stop and should_stop():
            warnings.append(f"Avbrutt etter {number - 1} av {len(parts)} deler.")
            break
        if on_progress:
            on_progress(number, len(parts), part)
        result = generator.generate(part, options)
        drafts += result.drafts
        deck_name = deck_name or result.deck_name
        tokens_in += result.input_tokens
        tokens_out += result.output_tokens
        warnings += result.warnings
    return Generation(drafts, deck_name, tokens_in, tokens_out, tuple(warnings))


def save(storage: Storage, drafts: list[CardDraft], source: Import,
         deck_id: int | None = None, new_deck_name: str = "") -> tuple[Deck, list[Card]]:
    """Lagrer forslagene som er huket av, i kortstokken `deck_id`, eller i en ny
    kortstokk som heter `new_deck_name`. Gir tilbake kortstokken og de nye kortene.

    Lagringen er alt eller ingenting. Går noe galt, slettes også en ny kortstokk igjen.
    """
    cards = [(d.front, d.back) for d in drafts if d.keep and d.status is not Status.INVALID]
    if not cards:
        raise ValueError("Ingen kort er huket av.")
    if (deck_id is None) == (not new_deck_name.strip()):
        raise ValueError("Velg enten en kortstokk eller et navn på en ny.")  # nøyaktig ett av dem

    created = None
    if deck_id is None:
        created = storage.create_deck(new_deck_name)  # gir ValueError hvis navnet er tatt
        deck_id = created.id
    try:
        added = storage.add_cards(deck_id, cards, source)
    except ValueError:
        if created is not None:
            storage.delete_deck(created.id)  # ikke la en tom, ny kortstokk bli liggende
        raise
    deck = next(d for d in storage.decks() if d.id == deck_id)
    return deck, added
