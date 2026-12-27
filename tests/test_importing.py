"""Tester for «Les inn»: rydding av kortforslag og lagring (uten Qt og uten nett)."""

import pytest

from flashkort.importing.cleanup import MAX_BACK, clean, normalize
from flashkort.importing.model import CardDraft, Status
from flashkort.importing.pipeline import save
from flashkort.storage import Import, Storage

PASTE = Import(kind="paste", method="rules")


@pytest.fixture
def storage():
    s = Storage(":memory:")
    yield s
    s.close()


def test_normalize_keeps_line_breaks_but_not_extra_spaces():
    assert normalize("  el   perro \n\n  (hankjønn)  ") == "el perro\n\n(hankjønn)"


def test_clean_marks_status_and_unchecks_the_bad_ones():
    drafts = [
        CardDraft("  Hund ", "perro"),  # finnes i stokken (andre store/små bokstaver og mellomrom)
        CardDraft("katt", "gato"),
        CardDraft("KATT", "el gato"),  # står to ganger
        CardDraft("fugl", "   "),  # mangler bakside
        CardDraft("Øl", "cerveza"),
        CardDraft("lang", "x" * (MAX_BACK + 1)),
    ]
    result = clean(drafts, existing_fronts=["hund", "øl "])
    assert [(d.front, d.status, d.keep) for d in result] == [
        ("Hund", Status.DUPLICATE, False),
        ("katt", Status.NEW, True),
        ("KATT", Status.REPEATED, False),
        ("fugl", Status.INVALID, False),
        ("Øl", Status.DUPLICATE, False),  # casefold() tar også æøå
        ("lang", Status.LONG, True),  # bare en advarsel
    ]


def test_clean_does_not_change_the_input():
    drafts = [CardDraft(" a ", "b")]
    clean(drafts, [])
    assert drafts[0].front == " a "


def test_save_into_existing_deck(storage):
    deck = storage.create_deck("Spansk")
    storage.add_card(deck.id, "hund", "perro")
    drafts = clean([CardDraft("hund", "perro"), CardDraft("katt", "gato")], [c.front for c in storage.cards(deck.id)])
    saved_deck, added = save(storage, drafts, PASTE, deck_id=deck.id)
    assert [c.front for c in added] == ["katt"]  # duplikatet var krysset bort
    assert saved_deck.card_count == 2
    assert storage.imports()[0].card_count == 1


def test_save_into_new_deck(storage):
    deck, added = save(storage, [CardDraft("mitokondrie", "kraftverk")], PASTE, new_deck_name="Biologi")
    assert deck.name == "Biologi" and deck.card_count == 1
    assert len(added) == 1


def test_save_needs_checked_cards_and_exactly_one_deck_choice(storage):
    deck = storage.create_deck("Spansk")
    with pytest.raises(ValueError, match="huket av"):
        save(storage, [CardDraft("a", "b", keep=False)], PASTE, deck_id=deck.id)
    with pytest.raises(ValueError, match="enten"):
        save(storage, [CardDraft("a", "b")], PASTE)
    with pytest.raises(ValueError, match="enten"):
        save(storage, [CardDraft("a", "b")], PASTE, deck_id=deck.id, new_deck_name="Ny")


def test_save_with_taken_name_creates_nothing(storage):
    storage.create_deck("Spansk")
    with pytest.raises(ValueError, match="finnes allerede"):
        save(storage, [CardDraft("a", "b")], PASTE, new_deck_name="spansk")
    assert [d.name for d in storage.decks()] == ["Spansk"]


def test_failed_save_removes_the_new_deck(storage, monkeypatch):
    def broken(*args, **kwargs):
        raise ValueError("noe gikk galt")

    monkeypatch.setattr(storage, "add_cards", broken)
    with pytest.raises(ValueError, match="noe gikk galt"):
        save(storage, [CardDraft("a", "b")], PASTE, new_deck_name="Biologi")
    assert storage.decks() == []
