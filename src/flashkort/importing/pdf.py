"""PDF-er: tittel, sidetall og oppdeling i biter som Claude kan lese.

Claude leser PDF-en selv (både teksten og et bilde av hver side), så vi trekker
ikke ut tekst her. Vi deler bare store PDF-er i biter:
- høyst PAGES_PER_PART sider, så hver forespørsel holder seg under 100 000 tokens
  (en side er ca. 1 500–3 000 tokens). Over det koster Haiku 5.5 fem ganger så mye.
- høyst MAX_PART_BYTES, fordi API-et tar høyst 32 MB per forespørsel, og base64
  gjør filen omtrent en tredjedel større.
"""

import io
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError

PAGES_PER_PART = 20
MAX_PART_BYTES = 24 * 1024 * 1024
TOKENS_PER_PAGE = 3000  # grovt anslag, i øvre ende, til kostnadsanslaget


class PdfError(ValueError):
    """PDF-en kan ikke leses (ødelagt, passordbeskyttet …). Meldingen kan vises til brukeren."""


@dataclass(frozen=True)
class PdfPart:
    first_page: int  # 1 = første side i hele PDF-en
    last_page: int
    data: bytes


def _open(path: Path) -> PdfReader:
    try:
        reader = PdfReader(path)
        if reader.is_encrypted and not reader.decrypt(""):  # noen PDF-er er «krypterte» med tomt passord
            raise PdfError("PDF-en er passordbeskyttet.")
        len(reader.pages)  # leser sidetreet, så feil kommer nå og ikke senere
        return reader
    except (PdfReadError, OSError, ValueError) as error:
        if isinstance(error, PdfError):
            raise
        raise PdfError(f"Kunne ikke lese PDF-en: {error}") from None


def read_pdf(path: Path) -> tuple[str, int]:
    """(tittel, antall sider). Tittelen er fra PDF-ens egenskaper, ellers filnavnet."""
    reader = _open(path)
    title = (reader.metadata.title or "").strip() if reader.metadata else ""
    return title or path.stem, len(reader.pages)


def split_pdf(path: Path, pages_per_part: int = PAGES_PER_PART, max_bytes: int = MAX_PART_BYTES) -> list[PdfPart]:
    """Deler PDF-en i biter. En liten PDF sendes som den er, i én bit."""
    reader = _open(path)
    count = len(reader.pages)
    if count <= pages_per_part and path.stat().st_size <= max_bytes:
        return [PdfPart(1, count, path.read_bytes())]
    parts: list[PdfPart] = []
    for start in range(0, count, pages_per_part):
        parts += _part(reader, start, min(start + pages_per_part, count), max_bytes)
    return parts


def _part(reader: PdfReader, start: int, end: int, max_bytes: int) -> list[PdfPart]:
    """Sidene start til end (0-basert, end ikke med). Blir biten for stor (mange
    bilder), deles den i to, helt ned til én side."""
    writer = PdfWriter()
    for index in range(start, end):
        writer.add_page(reader.pages[index])
    buffer = io.BytesIO()
    writer.write(buffer)
    data = buffer.getvalue()
    if len(data) <= max_bytes:
        return [PdfPart(start + 1, end, data)]
    if end - start == 1:
        raise PdfError(f"Side {start + 1} er for stor til å sendes til Claude ({len(data) // 1_000_000} MB).")
    middle = (start + end) // 2
    return _part(reader, start, middle, max_bytes) + _part(reader, middle, end, max_bytes)
