"""Rydding av kortforslag: jevner ut mellomrom og finner tomme, doble og lange kort.

Et forslag er et duplikat når forsiden er lik et kort som finnes i kortstokken
fra før, uten hensyn til store og små bokstaver (også æøå) eller mellomrom.
Duplikater og tomme kort blir krysset bort. Du kan krysse dem på igjen i gjennomgangen.
"""

from dataclasses import replace

from flashkort.importing.model import CardDraft, Status

# Over dette er kortet trolig et avsnitt, ikke et kort. Det er bare en advarsel.
MAX_FRONT = 300
MAX_BACK = 1000


def normalize(text: str) -> str:
    """Fjerner mellomrom foran og bak og doble mellomrom, men beholder linjeskift."""
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return "\n".join(lines).strip()


def key(text: str) -> str:
    """Nøkkel for å sammenligne forsider: «  Hund » og «hund» blir like."""
    return normalize(text).casefold()


def clean(drafts: list[CardDraft], existing_fronts: list[str]) -> list[CardDraft]:
    """Gir forslagene tilbake ryddet, med status og avkrysning.

    `existing_fronts` er forsidene i kortstokken kortene skal inn i (tom for en ny stokk).
    """
    taken = {key(front) for front in existing_fronts}
    seen: set[str] = set()
    result = []
    for draft in drafts:
        front, back = normalize(draft.front), normalize(draft.back)
        k = key(front)
        if not front or not back:
            status = Status.INVALID
        elif draft.likely_header:
            status = Status.HEADER
        elif k in taken:
            status = Status.DUPLICATE
        elif k in seen:
            status = Status.REPEATED
        elif len(front) > MAX_FRONT or len(back) > MAX_BACK:
            status = Status.LONG
        else:
            status = Status.NEW
        if front:
            seen.add(k)
        keep = status in (Status.NEW, Status.LONG)
        result.append(replace(draft, front=front, back=back, status=status, keep=keep))
    return result
