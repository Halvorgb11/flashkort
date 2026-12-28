"""Office-dokumenter: Word (.docx), PowerPoint (.pptx) og Excel (.xlsx), lest med
docxreader (`~/Dev/docxreader`, extraene `word`, `pptx` og `xlsx`).

Claude API leser ikke Office-filer, så vi gjør dem om til tekst her:
- `sections`: teksten (som markdown) delt ved hver overskrift, så lange dokumenter
  kan sendes til Claude i biter uten å kutte midt i et kapittel. I PowerPoint er
  hvert lysbilde en overskrift («## Lysbilde 3: Celler»), i Excel hvert ark.
- `tables`: cellene i hver tabell, rad for rad. Word og PowerPoint: `Block.rows`.
  Excel: docxreaders tabeller (`TABLE_READERS`), med overskriftsraden først.

Tabeller med to kolonner (ordlister, gloser, begrep – forklaring) blir kort
direkte med `table_drafts`, uten Claude.
"""

from dataclasses import dataclass
from pathlib import Path

from docxreader.blocks import DocumentError
from docxreader.readers import TABLE_READERS, load_document

from flashkort.importing.model import CardDraft

SUFFIXES = {".docx": "Word", ".pptx": "PowerPoint", ".xlsx": "Excel"}


class OfficeError(ValueError):
    """Filen kan ikke leses. Meldingen kan vises til brukeren."""


@dataclass(frozen=True)
class OfficeDocument:
    title: str  # tittelen i dokumentet, ellers filnavnet
    sections: tuple[str, ...]  # tekst (markdown), én per overskrift
    tables: tuple[list[list[str]], ...]  # cellene i hver tabell, rad for rad
    words: int


def read_office(path: Path) -> OfficeDocument:
    suffix = path.suffix.lower()
    name = SUFFIXES.get(suffix, "Office")
    try:
        blocks, _meta = load_document(str(path))  # metateksten (topp- og bunntekst) brukes ikke
        if suffix in TABLE_READERS:  # Excel: tabellene uten «Rad»-kolonnen som tekstversjonen har
            tables = tuple([t.header, *(cells for _number, cells in t.rows)] for t in TABLE_READERS[suffix](path)
                           if t.header)
        else:
            tables = tuple(b.rows for b in blocks if b.is_table and b.rows)
    except DocumentError as error:
        raise OfficeError(f"Kunne ikke lese {name}-filen: {error}") from None
    except Exception as error:  # noqa: BLE001  (en feil i et bibliotek skal vises, ikke krasje appen)
        raise OfficeError(f"Kunne ikke lese {name}-filen ({type(error).__name__}: {error}).") from None

    # Tittelen er den første overskriften på nivå 1 (Word-stilen «Tittel» eller «Overskrift 1»).
    title = next((b.heading_text for b in blocks if b.heading_level == 1), "") or path.stem
    sections: list[list[str]] = []
    for block in blocks:
        if block.heading_level or not sections:  # hver overskrift begynner en ny del
            sections.append([])
        sections[-1].append(block.markdown)
    return OfficeDocument(
        title=title,
        sections=tuple("\n\n".join(parts) for parts in sections if any(p.strip() for p in parts)),
        tables=tables,
        words=sum(b.words for b in blocks),
    )


def table_drafts(tables: tuple[list[list[str]], ...]) -> list[CardDraft]:
    """Kort fra tabeller med minst to kolonner: første kolonne er forsiden, andre er baksiden.

    - Første rad i hver tabell er ofte en overskrift («Norsk | Spansk»). Den merkes
      `likely_header`, så ryddingen krysser den bort (du kan krysse den på igjen).
    - En rad der alle cellene er like, er som regel en sammenslått mellomtittel
      («Dyr» over hele bredden). Den hoppes over.
    - Flere enn to kolonner: bare de to første brukes.
    """
    drafts = []
    for rows in tables:
        if not rows or max(len(row) for row in rows) < 2:
            continue  # én kolonne: ikke forside og bakside
        for index, row in enumerate(rows):
            cells = [cell.strip() for cell in row] + ["", ""]  # så row[1] alltid finnes
            if not any(cells) or len(set(c for c in cells[: len(row)])) == 1:
                continue  # tom rad, eller sammenslått mellomtittel
            drafts.append(CardDraft(cells[0], cells[1], likely_header=index == 0))
    return drafts
