"""Kortforslag med Claude: en del av et dokument (PDF-sider eller tekst) inn, kortforslag ut.

Ett kall per del til Messages API, med strukturert output: svaret valideres mot
skjemaet `_Answer` (Pydantic), så vi får en ferdig liste og slipper å tolke fritekst.

Modellen er Claude Haiku 5.5, valgt for å holde kostnaden nede (se ROADMAP.md).
Byttes ved å endre MODEL og PRICE_PER_MILLION.

Testene bruker aldri API-et: `ClaudeGenerator(client=...)` tar en falsk klient,
og resten av appen kan bruke en hvilken som helst generator med samme `generate`.
"""

import base64
from dataclasses import dataclass
from enum import Enum

import anthropic
from pydantic import BaseModel, ValidationError

from flashkort.importing import apikey
from flashkort.importing.model import CardDraft

MODEL = "claude-haiku-5-5"
PRICE_PER_MILLION = (0.10, 0.50)  # dollar per million tokens inn / ut, opptil 100 000 tokens per forespørsel
MAX_TOKENS = 16000  # god plass til svaret uten strømming

SYSTEM_PROMPT = """Du lager flashkort (forside og bakside) fra et dokument, til å pugge med repetisjon.

Slik lager du gode kort:
- Ett faktum, begrep eller én sammenheng per kort. Del lange svar opp i flere kort.
- Forsiden er et konkret spørsmål eller et begrep. Den må gi nok sammenheng til at spørsmålet ikke er tvetydig uten dokumentet.
- Baksiden er kort og presis: helst noen få ord eller én setning.
- Ingen ja/nei-spørsmål. Ikke spør om dokumentets oppbygging (sidetall, kapittelnummer, overskrifter) eller om forfatteren, med mindre det er en del av fagstoffet.
- Bare innhold som står i dokumentet. Ikke legg til egne fakta.
- Hopp over menyer, navigasjon, lenkelister, kildehenvisninger og annen støy som ikke er fagstoff (tekst fra nettsider har ofte slikt).

Feltene:
- front, back: forsiden og baksiden.
- source_excerpt: en kort, ordrett setning eller frase fra dokumentet som kortet bygger på (høyst ca. 200 tegn).
- page: sidenummeret i PDF-en du fikk, der 1 er første side. null hvis du fikk ren tekst eller et bilde.
- deck_name: et kort, beskrivende navn på en kortstokk for dette innholdet (2–5 ord), på samme språk som kortene."""


class Amount(Enum):
    """Hvor mange kort Claude skal lage. Verdien er teksten i veiviseren."""

    FEW = "Få"
    MEDIUM = "Middels"
    MANY = "Mange"


AMOUNT_GUIDANCE = {
    Amount.FEW: "bare de viktigste begrepene og faktaene",
    Amount.MEDIUM: "de viktigste begrepene, faktaene og sammenhengene",
    Amount.MANY: "så mange nyttige kort som mulig, også detaljer",
}


@dataclass(frozen=True)
class Options:
    amount: Amount = Amount.MEDIUM
    language: str = ""  # "" = samme språk som dokumentet
    focus: str = ""  # f.eks. «bare latinske navn»


@dataclass(frozen=True)
class Part:
    """Én forespørsel: PDF-sider, et bilde eller tekst."""

    pdf: bytes | None = None
    text: str = ""
    first_page: int = 1  # for PDF-sider: hvilke sider i hele dokumentet dette er
    last_page: int = 1
    image: bytes | None = None
    media_type: str = ""  # for bildet, f.eks. "image/jpeg"

    def describe(self) -> str:
        if self.image is not None:
            return "bildet"
        if self.pdf is None:
            return "teksten"
        return f"side {self.first_page}" if self.first_page == self.last_page else \
            f"side {self.first_page}–{self.last_page}"


@dataclass(frozen=True)
class Generation:
    """Det Claude laget fra én eller flere deler."""

    drafts: list[CardDraft]
    deck_name: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    warnings: tuple[str, ...] = ()  # f.eks. at Claude avslo én del; resten er med

    @property
    def cost_usd(self) -> float:
        price_in, price_out = PRICE_PER_MILLION
        return (self.input_tokens * price_in + self.output_tokens * price_out) / 1_000_000


class GeneratorError(RuntimeError):
    """Noe hindret hele forespørselen (ingen nøkkel, ingen nett …). Meldingen kan vises til brukeren."""


# Skjemaet for svaret. Feltnavnene står også i systemprompten.
class _Card(BaseModel):
    front: str
    back: str
    source_excerpt: str
    page: int | None


class _Answer(BaseModel):
    deck_name: str
    cards: list[_Card]


def _instructions(part: Part, options: Options) -> str:
    source = ("dette dokumentet" if part.pdf is not None else "dette bildet" if part.image is not None
              else "teksten under")
    language = (f"Skriv kortene på {options.language}." if options.language
                else "Skriv kortene på samme språk som dokumentet.")
    lines = [f"Lag flashkort fra {source}.", f"Mengde: {AMOUNT_GUIDANCE[options.amount]}.", language]
    if options.focus.strip():
        lines.append(f"Fokus: {options.focus.strip()}")
    if part.pdf is None and part.image is None:
        lines.append(f"\n<tekst>\n{part.text}\n</tekst>")
    return "\n".join(lines)


def _content(part: Part, options: Options) -> list[dict]:
    content = []
    if part.pdf is not None:  # PDF-en først, så instruksjonene
        data = base64.standard_b64encode(part.pdf).decode("ascii")  # uten linjeskift, som API-et krever
        content.append({"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": data}})
    if part.image is not None:  # bildet først, så instruksjonene
        data = base64.standard_b64encode(part.image).decode("ascii")
        content.append({"type": "image", "source": {"type": "base64", "media_type": part.media_type, "data": data}})
    content.append({"type": "text", "text": _instructions(part, options)})
    return content


class ClaudeGenerator:
    def __init__(self, client=None, model: str = MODEL):
        self._client = client
        self.model = model

    @property
    def client(self):
        if self._client is None:  # lages først når den trengs, så en manglende nøkkel gir feil her
            try:
                self._client = anthropic.Anthropic(api_key=apikey.api_key())
            except apikey.MissingApiKey as error:
                raise GeneratorError(str(error)) from None
        return self._client

    def generate(self, part: Part, options: Options) -> Generation:
        try:
            response = self.client.messages.parse(
                model=self.model,
                max_tokens=MAX_TOKENS,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": _content(part, options)}],
                output_config={"effort": "low"},  # kortlaging trenger lite tenking, og lav effort holder kostnaden nede
                output_format=_Answer,
            )
        except anthropic.AuthenticationError:
            raise GeneratorError("API-nøkkelen ble avvist. Sjekk at nøkkelen i nøkkelringen er riktig.") from None
        except anthropic.PermissionDeniedError:
            raise GeneratorError("API-nøkkelen har ikke tilgang til modellen.") from None
        except anthropic.RateLimitError:
            raise GeneratorError("For mange forespørsler akkurat nå. Vent litt og prøv igjen.") from None
        except anthropic.BadRequestError as error:  # f.eks. en PDF API-et ikke kan lese
            raise GeneratorError(f"Claude kunne ikke lese {part.describe()}: {error.message}") from None
        except anthropic.APIStatusError as error:
            raise GeneratorError(f"Feil hos Claude ({error.status_code}). Prøv igjen senere.") from None
        except anthropic.APIConnectionError:
            raise GeneratorError("Får ikke kontakt med Claude. Er du koblet til nettet?") from None
        except ValidationError:  # svaret ble kuttet eller passet ikke skjemaet
            return Generation([], warnings=(f"Svaret for {part.describe()} kunne ikke leses. Prøv «Få» kort.",))

        usage = response.usage
        tokens = {"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens}
        if response.stop_reason == "refusal":
            return Generation([], **tokens, warnings=(f"Claude ville ikke lage kort fra {part.describe()}.",))
        answer = response.parsed_output
        if response.stop_reason == "max_tokens" or answer is None:
            return Generation([], **tokens, warnings=(f"Svaret for {part.describe()} ble for langt. Prøv «Få» kort.",))
        drafts = [CardDraft(c.front, c.back, source_excerpt=c.source_excerpt, page=self._page(c.page, part))
                  for c in answer.cards]
        return Generation(drafts, deck_name=answer.deck_name.strip(), **tokens)

    @staticmethod
    def _page(page: int | None, part: Part) -> int | None:
        """Sidenummeret i hele dokumentet. Claude teller fra 1 i biten den fikk."""
        if part.pdf is None or page is None:
            return None
        return min(max(part.first_page + page - 1, part.first_page), part.last_page)
