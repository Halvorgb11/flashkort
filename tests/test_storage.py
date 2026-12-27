import sqlite3
from datetime import date, datetime

import pytest

from flashkort.storage import MIGRATIONS, SCHEMA_VERSION, Card, DeckNameTaken, Import, Storage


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


# --- Oppgradering av databasen ---


def test_new_database_gets_newest_schema(storage):
    assert storage._db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION


def test_old_database_is_upgraded_and_keeps_cards(tmp_path):
    path = tmp_path / "gammel.db"
    # Lag en database slik versjon 1 av appen gjorde det.
    db = sqlite3.connect(path)
    db.executescript(MIGRATIONS[0] + "PRAGMA user_version = 1;")
    db.execute("INSERT INTO decks (name) VALUES ('Spansk')")
    db.execute("INSERT INTO cards (deck_id, front, back) VALUES (1, 'hund', 'perro')")
    db.commit()
    db.close()

    storage = Storage(path)
    assert storage._db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    assert storage.cards(1) == [Card(id=1, deck_id=1, front="hund", back="perro", missed=False)]
    storage.record_answer(1, knew=False, first_in_round=True)  # de nye tabellene virker
    assert storage.decks()[0].missed_count == 1
    assert storage.cards_created() == 1  # telleren starter med kortene som fantes
    storage.add_card(1, "katt", "gato")
    assert storage.cards_created() == 2
    storage.close()


def test_failed_migration_changes_nothing(tmp_path, monkeypatch):
    path = tmp_path / "flashkort.db"
    Storage(path).close()
    # En ødelagt migrering nummer SCHEMA_VERSION + 1: første setning går bra, andre feiler.
    broken = MIGRATIONS + ["CREATE TABLE ny_tabell (x); THIS IS NOT SQL;"]
    monkeypatch.setattr("flashkort.storage.MIGRATIONS", broken)
    monkeypatch.setattr("flashkort.storage.SCHEMA_VERSION", len(broken))
    with pytest.raises(sqlite3.Error):
        Storage(path)

    db = sqlite3.connect(path)
    assert db.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS)  # ikke økt
    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "ny_tabell" not in tables  # første setning ble rullet tilbake
    db.close()


def test_database_from_newer_app_is_refused(tmp_path):
    path = tmp_path / "flashkort.db"
    db = sqlite3.connect(path)
    db.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
    db.close()
    with pytest.raises(RuntimeError):
        Storage(path)


# --- Svar og «kunne ikke»-merking ---


def test_first_answer_in_round_sets_and_clears_mark(storage):
    deck = storage.create_deck("Spansk")
    hund = storage.add_card(deck.id, "hund", "perro")
    katt = storage.add_card(deck.id, "katt", "gato")

    storage.record_answer(hund.id, knew=False, first_in_round=True)
    storage.record_answer(katt.id, knew=True, first_in_round=True)
    assert [c.front for c in storage.cards(deck.id, only_missed=True)] == ["hund"]
    assert storage.decks()[0].missed_count == 1
    assert storage.cards(deck.id)[0].missed is True

    storage.record_answer(hund.id, knew=True, first_in_round=True)  # ny runde: kunne det med en gang
    assert storage.cards(deck.id, only_missed=True) == []


def test_repeat_answers_do_not_change_mark(storage):
    deck = storage.create_deck("Spansk")
    hund = storage.add_card(deck.id, "hund", "perro")
    storage.record_answer(hund.id, knew=False, first_in_round=True)
    storage.record_answer(hund.id, knew=True, first_in_round=False)  # kunne det da det kom igjen
    assert [c.front for c in storage.cards(deck.id, only_missed=True)] == ["hund"]  # fortsatt merket


def test_editing_card_keeps_mark(storage):
    deck = storage.create_deck("Spansk")
    hund = storage.add_card(deck.id, "hund", "pero")
    storage.record_answer(hund.id, knew=False, first_in_round=True)
    assert storage.update_card(hund.id, "hund", "perro").missed is True


def test_answer_for_missing_card(storage):
    with pytest.raises(ValueError):
        storage.record_answer(999, knew=True, first_in_round=True)


def test_cards_created_counts_deleted_cards_too(storage):
    deck = storage.create_deck("Spansk")
    hund = storage.add_card(deck.id, "hund", "perro")
    storage.add_card(deck.id, "katt", "gato")
    storage.delete_card(hund.id)
    assert (storage.cards_created(), storage.card_count()) == (2, 1)


def test_failed_add_card_does_not_count(storage):
    with pytest.raises(ValueError):
        storage.add_card(999, "hund", "perro")  # stokken finnes ikke
    assert storage.cards_created() == 0


def test_study_days_use_local_date(storage):
    deck = storage.create_deck("Spansk")
    hund = storage.add_card(deck.id, "hund", "perro")
    for when in ["2026-12-13T23:59:59", "2026-12-14T00:00:01", "2026-12-14T18:00:00"]:
        storage.record_answer(hund.id, knew=True, first_in_round=True, when=datetime.fromisoformat(when))
    assert storage.study_days() == [date(2026, 12, 13), date(2026, 12, 14)]


# --- Mange kort på én gang og innlesinger (migrering 4) ---


def test_add_cards_saves_all_and_counts_them(storage):
    deck = storage.create_deck("Spansk")
    added = storage.add_cards(deck.id, [(" hund ", "perro"), ("katt", "gato")])
    assert [(c.front, c.back) for c in added] == [("hund", "perro"), ("katt", "gato")]
    assert [c.front for c in storage.cards(deck.id)] == ["hund", "katt"]
    assert storage.cards_created() == 2
    assert storage.imports() == []  # uten source lagres ingen innlesing


def test_add_cards_is_all_or_nothing(storage):
    deck = storage.create_deck("Spansk")
    with pytest.raises(ValueError, match="begge|både"):
        storage.add_cards(deck.id, [("hund", "perro"), ("katt", "  ")])
    with pytest.raises(ValueError, match="kortstokk"):
        storage.add_cards(9999, [("hund", "perro")])
    assert storage.cards(deck.id) == []
    assert storage.cards_created() == 0
    assert storage.imports() == []


def test_add_cards_records_where_they_came_from(storage):
    deck = storage.create_deck("Biologi")
    source = Import(kind="file", method="claude-haiku-5-5", origin="/tmp/celler.pdf", title="Celler",
                    input_tokens=1200, output_tokens=300)
    storage.add_cards(deck.id, [("mitokondrie", "cellens kraftverk"), ("ribosom", "lager proteiner")], source)
    storage.add_card(deck.id, "for hånd", "ikke fra en innlesing")

    [record] = storage.imports()
    assert (record.kind, record.method, record.title, record.card_count) == ("file", "claude-haiku-5-5", "Celler", 2)
    assert (record.input_tokens, record.output_tokens) == (1200, 300)
    assert record.created_at[:4].isdigit() and "T" in record.created_at  # lokal tid som ISO-tekst


def test_deleting_cards_keeps_the_import(storage):
    deck = storage.create_deck("Biologi")
    storage.add_cards(deck.id, [("a", "b")], Import(kind="paste", method="rules"))
    storage.delete_deck(deck.id)
    [record] = storage.imports()
    assert record.card_count == 0  # historikken finnes, kortene er borte


def test_add_no_cards_does_nothing(storage):
    deck = storage.create_deck("Spansk")
    assert storage.add_cards(deck.id, [], Import(kind="paste", method="rules")) == []
    assert storage.imports() == []


def test_upgrade_from_version_3_keeps_cards_without_import(tmp_path):
    path = tmp_path / "v3.db"
    db = sqlite3.connect(path)
    db.executescript("".join(MIGRATIONS[:3]) + "PRAGMA user_version = 3;")
    db.execute("INSERT INTO decks (name) VALUES ('Spansk')")
    db.execute("INSERT INTO cards (deck_id, front, back) VALUES (1, 'hund', 'perro')")
    db.commit()
    db.close()

    storage = Storage(path)
    assert storage._db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    assert storage._db.execute("SELECT import_id FROM cards").fetchall() == [(None,)]
    storage.add_cards(1, [("katt", "gato")], Import(kind="paste", method="rules"))
    assert storage.imports()[0].card_count == 1
    storage.close()
