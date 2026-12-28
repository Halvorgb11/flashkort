"""Nettsider: hent en side og finn teksten, så Claude kan lage kort av den.

Siden hentes med `urllib` fra standardbiblioteket, og HTML gjøres om til tekst
med `html_to_text` fra docxreader (også standardbiblioteket). Først renser vi
HTML-en (`clean_html`):
- bare selve innholdet: artikkelteksten på Wikipedia (`mw-content-text`),
  ellers <main> eller <article>, ellers hele <body>
- uten menyer, skjemaer og skript (<nav>, <aside>, <footer>, <form> …)
- uten elementer med kjente støyklasser: redigeringslenker, fotnotetall,
  kildelister, navigasjonsbokser, innholdsfortegnelse (se NOISE_CLASSES)
Resten av støyen ber vi Claude hoppe over (se SYSTEM_PROMPT i generator.py).

Peker adressen på en PDF, lastes den ned til en midlertidig fil og leses som en PDF.
"""

import html
import re
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

from docxreader.readers.htmltext import html_to_text

MAX_BYTES = 25_000_000
TIMEOUT = 20  # sekunder
USER_AGENT = "flashkort/0.1 (python-urllib)"  # ingen personlige opplysninger
HTML_TYPES = {"text/html", "application/xhtml+xml"}

# Elementer uten slutt-tag
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
# Elementer som aldri er fagstoff
SKIP_TAGS = {"nav", "aside", "footer", "form", "button", "select", "script", "style", "noscript", "svg", "template"}
# Klasser for støy, de fleste fra Wikipedia (der de er mest brukt), men også vanlige andre steder
NOISE_CLASSES = {
    "mw-editsection",  # [rediger | rediger kilde]
    "reference", "references", "reflist", "mw-references-wrap",  # fotnotetall [2] og kildelister
    "navbox", "vertical-navbox", "sidebar", "catlinks", "printfooter",  # navigasjon og kategorier
    "toc", "mw-jump-link", "noprint", "mw-indicators", "hatnote", "shortdescription",
    "cookie-banner", "share", "social", "breadcrumb",
}
# Avsnitt bakerst i artikler som aldri gir gode kort (sammenlignes uten store/små bokstaver)
NOISE_HEADINGS = {"referanser", "kilder", "litteratur", "eksterne lenker", "se også", "fotnoter", "noter",
                  "references", "sources", "external links", "see also", "further reading", "notes"}


class WebError(ValueError):
    """Siden kan ikke hentes eller leses. Meldingen kan vises til brukeren."""


@dataclass(frozen=True)
class WebPage:
    url: str
    title: str
    sections: tuple[str, ...] = ()  # teksten delt ved overskriftene
    pdf_path: Path | None = None  # adressen var en PDF (lastet ned hit)

    @property
    def words(self) -> int:
        return sum(len(section.split()) for section in self.sections)


def normalize_url(text: str) -> str | None:
    """«no.wikipedia.org/wiki/Celle» → «https://no.wikipedia.org/wiki/Celle». None hvis det ikke er en adresse."""
    text = text.strip()
    if not text or any(c.isspace() for c in text):
        return None
    if not re.match(r"^https?://", text, re.IGNORECASE):
        if "://" in text or "." not in text.split("/")[0]:
            return None  # f.eks. ftp:// eller et vanlig ord
        text = "https://" + text
    return text


def fetch(url: str) -> WebPage:
    request = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/pdf;q=0.9,*/*;q=0.5",
        "Accept-Language": "nb,no;q=0.9,en;q=0.7",
    })
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            content_type = response.headers.get_content_type()
            charset = response.headers.get_content_charset() or "utf-8"
            data = response.read(MAX_BYTES + 1)
            final_url = response.geturl()  # etter eventuelle omdirigeringer
    except urllib.error.HTTPError as error:
        raise WebError(f"Siden svarte med feil {error.code} ({error.reason}).") from None
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        reason = getattr(error, "reason", error)
        raise WebError(f"Fikk ikke hentet siden. Er du koblet til nettet? ({reason})") from None
    if len(data) > MAX_BYTES:
        raise WebError("Siden er for stor (over 25 MB).")

    if content_type == "application/pdf" or data.startswith(b"%PDF"):
        folder = Path(tempfile.mkdtemp(prefix="flashkort-"))
        name = Path(urllib.parse.urlparse(final_url).path).name or "nedlastet.pdf"
        path = folder / (name if name.lower().endswith(".pdf") else name + ".pdf")
        path.write_bytes(data)
        return WebPage(final_url, path.stem, pdf_path=path)
    if content_type not in HTML_TYPES and content_type != "text/plain":
        raise WebError(f"Adressen gir ikke en nettside eller PDF, men «{content_type}».")

    page = data.decode(charset, errors="replace")
    if content_type == "text/plain":
        return WebPage(final_url, Path(final_url).name, sections=(page,))
    return WebPage(final_url, page_title(page) or final_url, sections=page_sections(page))


def page_title(page: str) -> str:
    match = re.search(r"<title[^>]*>(.*?)</title>", page, re.IGNORECASE | re.DOTALL)
    return " ".join(html.unescape(match.group(1)).split()) if match else ""


class _Cleaner(HTMLParser):
    """Bygger en forenklet HTML av innholdet: bare tagnavn (html_to_text trenger ikke
    attributtene) og tekst, uten støy. Tåler HTML der slutt-tagger mangler."""

    def __init__(self, content: str):
        super().__init__(convert_charrefs=True)
        self.content = content  # "mw-content-text", "main", "article", "body", eller "" for hele dokumentet
        self.out: list[str] = []
        self.stack: list[str] = []  # åpne elementer
        # Nivået der innholdselementet startet. 0 = hele dokumentet (siden har ikke engang <body>).
        self.inside_at: int | None = 0 if content == "" else None
        self.skip_at: int | None = None  # nivået der et element som hoppes over, startet

    def _is_content(self, tag: str, attrs: dict) -> bool:
        return attrs.get("id") == self.content if self.content == "mw-content-text" else tag == self.content

    def handle_starttag(self, tag, attr_list):
        attrs = {name: value or "" for name, value in attr_list}
        if tag in VOID_TAGS:
            if self._emitting() and tag == "br":
                self.out.append("<br>")
            return
        self.stack.append(tag)
        level = len(self.stack)
        if self.inside_at is None and self._is_content(tag, attrs):
            self.inside_at = level
            return
        noisy = tag in SKIP_TAGS or bool(NOISE_CLASSES & set(attrs.get("class", "").split()))
        if self.skip_at is None and self.inside_at is not None and (noisy or attrs.get("role") == "navigation"):
            self.skip_at = level
        elif self._emitting():
            self.out.append(f"<{tag}>")

    def handle_endtag(self, tag):
        if tag not in self.stack:
            return  # slutt-tagg uten start-tagg: ignoreres
        while self.stack:  # lukk også elementer som manglet slutt-tagg
            level = len(self.stack)
            closed = self.stack.pop()
            if self.skip_at == level:
                self.skip_at = None
            elif self.inside_at == level:
                self.inside_at = None
                self.content = ""  # bare det første innholdselementet
            elif self._emitting():
                self.out.append(f"</{closed}>")
            if closed == tag:
                break

    def handle_data(self, data):
        if self._emitting():
            self.out.append(html.escape(data, quote=False))

    def _emitting(self) -> bool:
        return self.inside_at is not None and self.skip_at is None


def clean_html(page: str) -> str:
    """Bare innholdet på siden, uten menyer og støy (se modul-docstringen)."""
    if re.search(r"""id=["']mw-content-text["']""", page):
        content = "mw-content-text"
    else:
        tags = [tag for tag in ("main", "article", "body") if re.search(rf"<{tag}\b", page, re.IGNORECASE)]
        content = tags[0] if tags else ""  # uten <body>: hele dokumentet
    cleaner = _Cleaner(content)
    cleaner.feed(page)
    cleaner.close()
    return "".join(cleaner.out)


def page_sections(page: str) -> tuple[str, ...]:
    """Teksten på siden, delt ved overskriftene (html_to_text gir dem som «# …»)."""
    text = html_to_text(clean_html(page))
    sections: list[list[str]] = []
    for line in text.split("\n"):
        if line.startswith("#") or not sections:
            sections.append([])
        sections[-1].append(line)
    kept = [lines for lines in sections if lines[0].lstrip("#").strip().casefold() not in NOISE_HEADINGS]
    return tuple(s for s in ("\n".join(lines).strip() for lines in kept) if s)
