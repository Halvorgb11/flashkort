"""Dataklassene i «Les inn»."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


@dataclass(frozen=True)
class Document:
    """Det en kilde blir til, før kortene lages.

    Enten tekst (limt inn, eller lest ut av en Word-fil), eller en fil som Claude
    skal lese selv (PDF), eller begge deler.
    """

    kind: str  # "paste", "file" eller "url", som `Import.kind`
    title: str = ""  # forslag til navn på kortstokken, f.eks. tittelen på PDF-en
    text: str = ""
    origin: str = ""  # filsti eller URL
    path: Path | None = None  # filen Claude skal lese (PDF)


class Status(Enum):
    """Hva ryddingen fant ut om et kortforslag. Verdien er teksten i gjennomgangen."""

    NEW = "Ny"
    DUPLICATE = "Finnes allerede"  # samme forside finnes i kortstokken
    REPEATED = "Står to ganger"  # samme forside tidligere i denne innlesingen
    INVALID = "Mangler tekst"  # tom forside eller bakside
    LONG = "Veldig lang"  # bare en advarsel: kortet er fortsatt huket av


@dataclass(frozen=True)
class CardDraft:
    """Et kortforslag, før det er godkjent og lagret."""

    front: str
    back: str
    source_excerpt: str = ""  # det kortet bygger på (fra Claude), vises i gjennomgangen
    page: int | None = None  # sidenummer i PDF-en
    status: Status = Status.NEW
    keep: bool = True  # huket av i gjennomgangen = skal lagres
