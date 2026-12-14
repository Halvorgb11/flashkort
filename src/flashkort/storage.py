"""Lagring av kortstokker og kort i en SQLite-database (én fil på disken).

All kontakt med databasen går gjennom klassen `Storage`. Resten av appen
(grensesnittet) ser bare de enkle dataklassene `Deck` og `Card`, og vet ikke
at det finnes SQL under. Da kan lagringen testes uten Qt, og den kan byttes
ut senere uten å røre grensesnittet.
"""

import sqlite3
from dataclasses import dataclass
from pathlib import Path

# Øk dette tallet når tabellene endres, og legg inn oppgraderingskode i
# `_create_tables`, så gamle databasefiler kan oppgraderes i stedet for å slettes.
SCHEMA_VERSION = 1


@dataclass(frozen=True)
class Deck:
    id: int
    name: str
    card_count: int


@dataclass(frozen=True)
class Card:
    id: int
    deck_id: int
    front: str  # spørsmålet
    back: str  # svaret


class DeckNameTaken(ValueError):
    """Det finnes allerede en kortstokk med dette navnet."""


class Storage:
    def __init__(self, path: Path | str):
        """Åpner (eller lager) databasen i `path`. Bruk ":memory:" i tester."""
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path)
        self._db.execute("PRAGMA foreign_keys = ON")  # SQLite sjekker ikke REFERENCES uten denne
        self._create_tables()

    def _create_tables(self) -> None:
        version = self._db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:  # ny, tom database
            with self._db:  # alt eller ingenting: avbrytes noe, rulles alt tilbake
                self._db.executescript(
                    """
                    CREATE TABLE decks (
                        id         INTEGER PRIMARY KEY,
                        name       TEXT NOT NULL UNIQUE COLLATE NOCASE,
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );
                    CREATE TABLE cards (
                        id         INTEGER PRIMARY KEY,
                        deck_id    INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
                        front      TEXT NOT NULL,
                        back       TEXT NOT NULL,
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );
                    CREATE INDEX cards_by_deck ON cards(deck_id);
                    """
                )
                self._db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        elif version > SCHEMA_VERSION:
            raise RuntimeError(
                f"Databasen er laget av en nyere versjon av flashkort (skjema {version})."
            )

    def close(self) -> None:
        self._db.close()

    # --- Kortstokker ---

    def create_deck(self, name: str) -> Deck:
        name = name.strip()
        if not name:
            raise ValueError("Kortstokken må ha et navn.")
        try:
            with self._db:
                cursor = self._db.execute("INSERT INTO decks (name) VALUES (?)", (name,))
        except sqlite3.IntegrityError:  # brudd på UNIQUE: navnet er tatt
            raise DeckNameTaken(f"Det finnes allerede en kortstokk som heter «{name}».") from None
        return Deck(id=cursor.lastrowid, name=name, card_count=0)

    def decks(self) -> list[Deck]:
        """Alle kortstokker i alfabetisk rekkefølge, med antall kort i hver."""
        rows = self._db.execute(
            """
            SELECT decks.id, decks.name, COUNT(cards.id)
            FROM decks LEFT JOIN cards ON cards.deck_id = decks.id
            GROUP BY decks.id
            ORDER BY decks.name COLLATE NOCASE
            """
        )
        return [Deck(id=row[0], name=row[1], card_count=row[2]) for row in rows]

    def rename_deck(self, deck_id: int, name: str) -> None:
        name = name.strip()
        if not name:
            raise ValueError("Kortstokken må ha et navn.")
        try:
            with self._db:
                cursor = self._db.execute("UPDATE decks SET name = ? WHERE id = ?", (name, deck_id))
        except sqlite3.IntegrityError:
            raise DeckNameTaken(f"Det finnes allerede en kortstokk som heter «{name}».") from None
        if cursor.rowcount == 0:  # ingen rad ble endret: id-en finnes ikke
            raise ValueError(f"Fant ingen kortstokk med id {deck_id}.")

    def delete_deck(self, deck_id: int) -> None:
        """Sletter kortstokken og alle kortene i den (ON DELETE CASCADE)."""
        with self._db:
            cursor = self._db.execute("DELETE FROM decks WHERE id = ?", (deck_id,))
        if cursor.rowcount == 0:
            raise ValueError(f"Fant ingen kortstokk med id {deck_id}.")

    # --- Kort ---

    def add_card(self, deck_id: int, front: str, back: str) -> Card:
        front, back = front.strip(), back.strip()
        if not front or not back:
            raise ValueError("Kortet må ha tekst både på forsiden og baksiden.")
        try:
            with self._db:
                cursor = self._db.execute(
                    "INSERT INTO cards (deck_id, front, back) VALUES (?, ?, ?)",
                    (deck_id, front, back),
                )
        except sqlite3.IntegrityError:  # brudd på REFERENCES: kortstokken finnes ikke
            raise ValueError(f"Fant ingen kortstokk med id {deck_id}.") from None
        return Card(id=cursor.lastrowid, deck_id=deck_id, front=front, back=back)

    def update_card(self, card_id: int, front: str, back: str) -> Card:
        """Endrer teksten på et kort og gir tilbake det oppdaterte kortet."""
        front, back = front.strip(), back.strip()
        if not front or not back:
            raise ValueError("Kortet må ha tekst både på forsiden og baksiden.")
        with self._db:
            # RETURNING gir oss raden slik den ble lagret. fetchall() kjører spørringen helt ferdig før commit.
            rows = self._db.execute(
                "UPDATE cards SET front = ?, back = ? WHERE id = ? RETURNING id, deck_id, front, back",
                (front, back, card_id),
            ).fetchall()
        if not rows:
            raise ValueError(f"Fant ikke kort med id {card_id}.")
        return Card(*rows[0])

    def delete_card(self, card_id: int) -> None:
        with self._db:
            cursor = self._db.execute("DELETE FROM cards WHERE id = ?", (card_id,))
        if cursor.rowcount == 0:
            raise ValueError(f"Fant ikke kort med id {card_id}.")

    def cards(self, deck_id: int) -> list[Card]:
        """Alle kort i en kortstokk, i den rekkefølgen de ble lagt til."""
        rows = self._db.execute(
            "SELECT id, deck_id, front, back FROM cards WHERE deck_id = ? ORDER BY id",
            (deck_id,),
        )
        return [Card(*row) for row in rows]
