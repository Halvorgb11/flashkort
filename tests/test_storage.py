import pytest

from flashkort.storage import Card, DeckNameTaken, Storage


@pytest.fixture
def storage():
    s = Storage(":memory:")  # database bare i minnet, forsvinner etter testen
    yield s
    s.close()


def test_new_database_has_no_decks(storage):
    assert storage.decks() == []


def test_create_deck_and_list_it(storage):
    deck = storage.create_deck("  Spansk  ")
    assert deck.name == "Spansk"  # mellomrom rundt navnet fjernes
    assert [d.name for d in storage.decks()] == ["Spansk"]


def test_decks_are_sorted_alphabetically_ignoring_case(storage):
    for name in ["tysk", "Fransk", "spansk"]:
        storage.create_deck(name)
    assert [d.name for d in storage.decks()] == ["Fransk", "spansk", "tysk"]


def test_deck_name_must_be_unique_ignoring_case(storage):
    storage.create_deck("Spansk")
    with pytest.raises(DeckNameTaken):
        storage.create_deck("spansk")


def test_deck_name_cannot_be_empty(storage):
    with pytest.raises(ValueError):
        storage.create_deck("   ")


def test_add_cards_and_count_them(storage):
    spansk = storage.create_deck("Spansk")
    tysk = storage.create_deck("Tysk")
    storage.add_card(spansk.id, "hund", "perro")
    storage.add_card(spansk.id, "katt", "gato")
    storage.add_card(tysk.id, "hund", "Hund")

    counts = {d.name: d.card_count for d in storage.decks()}
    assert counts == {"Spansk": 2, "Tysk": 1}
    assert [c.back for c in storage.cards(spansk.id)] == ["perro", "gato"]  # i rekkefølgen de ble lagt til


def test_card_text_keeps_inner_lines_but_not_outer_whitespace(storage):
    deck = storage.create_deck("Kjemi")
    card = storage.add_card(deck.id, "  Vann  ", "\nH₂O\n(to hydrogen, ett oksygen)\n")
    assert card == Card(id=card.id, deck_id=deck.id, front="Vann", back="H₂O\n(to hydrogen, ett oksygen)")
    assert storage.cards(deck.id) == [card]


@pytest.mark.parametrize("front, back", [("", "svar"), ("spørsmål", "  ")])
def test_card_needs_both_sides(storage, front, back):
    deck = storage.create_deck("Spansk")
    with pytest.raises(ValueError):
        storage.add_card(deck.id, front, back)


def test_card_needs_existing_deck(storage):
    with pytest.raises(ValueError):
        storage.add_card(999, "hund", "perro")


def test_data_survives_reopening_the_file(tmp_path):
    path = tmp_path / "undermappe" / "flashkort.db"  # mappen lages automatisk
    first = Storage(path)
    deck = first.create_deck("Spansk")
    first.add_card(deck.id, "hund", "perro")
    first.close()

    second = Storage(path)
    assert [(d.name, d.card_count) for d in second.decks()] == [("Spansk", 1)]
    second.close()


# --- Redigering ---


def test_rename_deck(storage):
    deck = storage.create_deck("Spansk")
    storage.rename_deck(deck.id, "  Spansk 1  ")
    assert [d.name for d in storage.decks()] == ["Spansk 1"]


def test_rename_deck_to_same_name_with_other_case(storage):
    deck = storage.create_deck("spansk")
    storage.rename_deck(deck.id, "Spansk")  # samme stokk, så det er ikke en navnekonflikt
    assert [d.name for d in storage.decks()] == ["Spansk"]


def test_rename_deck_to_taken_name(storage):
    storage.create_deck("Spansk")
    tysk = storage.create_deck("Tysk")
    with pytest.raises(DeckNameTaken):
        storage.rename_deck(tysk.id, "SPANSK")


@pytest.mark.parametrize("deck_id, name", [(1, "  "), (999, "Nytt navn")])
def test_rename_deck_needs_name_and_existing_deck(storage, deck_id, name):
    storage.create_deck("Spansk")  # får id 1
    with pytest.raises(ValueError):
        storage.rename_deck(deck_id, name)


def test_delete_deck_deletes_its_cards(storage):
    spansk = storage.create_deck("Spansk")
    tysk = storage.create_deck("Tysk")
    storage.add_card(spansk.id, "hund", "perro")
    storage.add_card(tysk.id, "hund", "Hund")

    storage.delete_deck(spansk.id)
    assert [d.name for d in storage.decks()] == ["Tysk"]
    assert storage.cards(spansk.id) == []
    assert len(storage.cards(tysk.id)) == 1  # de andre stokkene er urørt
    with pytest.raises(ValueError):
        storage.delete_deck(spansk.id)  # finnes ikke lenger


def test_update_card(storage):
    deck = storage.create_deck("Spansk")
    card = storage.add_card(deck.id, "hund", "pero")
    updated = storage.update_card(card.id, " hund ", " perro ")
    assert updated == Card(id=card.id, deck_id=deck.id, front="hund", back="perro")
    assert storage.cards(deck.id) == [updated]


@pytest.mark.parametrize("front, back", [("", "perro"), ("hund", " ")])
def test_update_card_needs_both_sides(storage, front, back):
    deck = storage.create_deck("Spansk")
    card = storage.add_card(deck.id, "hund", "perro")
    with pytest.raises(ValueError):
        storage.update_card(card.id, front, back)
    assert storage.cards(deck.id) == [card]  # ingenting ble endret


def test_update_and_delete_missing_card(storage):
    with pytest.raises(ValueError):
        storage.update_card(999, "hund", "perro")
    with pytest.raises(ValueError):
        storage.delete_card(999)


def test_delete_card(storage):
    deck = storage.create_deck("Spansk")
    hund = storage.add_card(deck.id, "hund", "perro")
    katt = storage.add_card(deck.id, "katt", "gato")
    storage.delete_card(hund.id)
    assert storage.cards(deck.id) == [katt]
