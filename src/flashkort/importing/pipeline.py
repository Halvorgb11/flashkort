"""Rørledningen i «Les inn». Foreløpig bare siste steg: lagring av godkjente forslag."""

from flashkort.importing.model import CardDraft, Status
from flashkort.storage import Card, Deck, Import, Storage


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
