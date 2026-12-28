"""Kildene i «Les inn»: én inngang for alle filtypene (`load_file`) og nettsider (`load_web`).

Hver kilde blir en `FileSource` med det veiviseren trenger:
- `parts`: det Claude skal lese (PDF-sider, et bilde eller tekstbiter)
- `table_cards`: kort fra tabeller med to kolonner (Office), uten Claude
- `text`: innholdet i en tekstfil, som legges i tekstfeltet (de faste reglene
  eller Claude kan brukes på det, akkurat som på innlimt tekst)

Brukes av veiviseren (`import_dialog.py`) og av `tools/try_generator.py`.
"""

from dataclasses import dataclass, replace
from pathlib import Path

from flashkort.importing import images, office, pipeline
from flashkort.importing.generator import Part
from flashkort.importing.images import ImageError, prepare_image
from flashkort.importing.model import CardDraft, Document
from flashkort.importing.office import OfficeError, read_office, table_drafts
from flashkort.importing.pdf import PdfError, read_pdf
from flashkort.importing.web import WebPage

TEXT_SUFFIXES = (".txt", ".md", ".csv", ".tsv")
SUPPORTED = (".pdf", *office.SUFFIXES, *TEXT_SUFFIXES, *images.MEDIA_TYPES)
FILE_FILTER = "Dokumenter og bilder (" + " ".join(f"*{suffix}" for suffix in SUPPORTED) + ")"


class SourceError(ValueError):
    """Kilden kan ikke leses. Meldingen kan vises til brukeren."""


@dataclass(frozen=True)
class FileSource:
    kind: str  # "pdf", "office", "text", "image" eller "web"
    title: str  # forslag til navn på kortstokken
    summary: str  # vises i veiviseren, f.eks. «34 sider · 2,1 MB»
    origin: str  # filsti eller URL
    parts: tuple[Part, ...] = ()
    table_cards: tuple[CardDraft, ...] = ()
    text: str = ""  # tekstfiler


def file_size(size: int) -> str:
    """«340 kB» eller «2,1 MB»."""
    if size < 1_000_000:
        return f"{max(1, round(size / 1000))} kB"
    return f"{size / 1_000_000:.1f}".replace(".", ",") + " MB"


def spaced(n: int) -> str:
    """12 345 med mellomrom som tusenskille (bare tallet, så andre komma står i fred)."""
    return f"{n:,}".replace(",", " ")


def read_text_file(path: Path) -> str:
    """UTF-8 (også med BOM fra Excel/Notisblokk), ellers Windows-1252 (eldre filer)."""
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def load_file(path: Path) -> FileSource:
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise SourceError("Filtypen støttes ikke. Velg en PDF, et Office-dokument (Word, PowerPoint, Excel), "
                          "en tekstfil (.txt, .md, .csv, .tsv) eller et bilde.")
    try:
        size = file_size(path.stat().st_size)
        if suffix == ".pdf":
            title, pages = read_pdf(path)
            parts = tuple(pipeline.parts_of(Document(kind="file", path=path)))
            return FileSource("pdf", title, f"{pages} sider · {size}", str(path), parts)
        if suffix in office.SUFFIXES:
            doc = read_office(path)
            tables = f"{len(doc.tables)} tabell" + ("er" if len(doc.tables) != 1 else "")
            parts = tuple(pipeline.parts_of(Document(kind="file", sections=doc.sections)))
            return FileSource("office", doc.title, f"{spaced(doc.words)} ord · {tables} · {size}", str(path),
                              parts, tuple(table_drafts(doc.tables)))
        if suffix in TEXT_SUFFIXES:
            return FileSource("text", path.stem, size, str(path), text=read_text_file(path))
        image = prepare_image(path.read_bytes())
        return FileSource("image", path.stem, f"{image.width} × {image.height} piksler · {size}", str(path),
                          (Part(image=image.data, media_type=image.media_type),))
    except (PdfError, OfficeError, ImageError) as error:
        raise SourceError(str(error)) from None
    except OSError as error:
        raise SourceError(f"Kunne ikke åpne filen: {error.strerror or error}") from None


def load_web(page: WebPage) -> FileSource:
    """En hentet nettside (eller PDF fra nettet) som kilde. Opphavet er adressen."""
    if page.pdf_path is not None:
        return replace(load_file(page.pdf_path), origin=page.url)
    parts = tuple(Part(text=t) for t in pipeline.pack_sections(page.sections))
    return FileSource("web", page.title, f"{spaced(page.words)} ord", page.url, parts)
