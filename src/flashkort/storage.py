"""Lagring av kortstokker og kort i en SQLite-database (én fil på disken).

All kontakt med databasen går gjennom klassen `Storage`. Resten av appen
(grensesnittet) ser bare de enkle dataklassene `Deck` og `Card`, og vet ikke
at det finnes SQL under. Da kan lagringen testes uten Qt, og den kan byttes
ut senere uten å røre grensesnittet.
"""

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

# Oppgraderinger av databasen, i rekkefølge. Nummeret på den siste som er kjørt,
# ligger i `PRAGMA user_version` i databasefilen. Ved oppstart kjøres de som
# mangler, så eldre databasefiler oppgraderes i stedet for å slettes.
# Endre ALDRI en migrering som er tatt i bruk: legg til en ny bakerst.
MIGRATIONS = [
    # 1: kortstokker og kort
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
    """,
    # 2: svarhistorikk og «kunne ikke»-merking
    """
    -- 1 = du svarte «Kunne ikke» første gang kortet kom opp sist du øvde på det
    ALTER TABLE cards ADD COLUMN missed INTEGER NOT NULL DEFAULT 0;

    -- Ett svar per rad. card_id blir NULL hvis kortet slettes, så historikken
    -- (og statistikken) beholdes.
    CREATE TABLE reviews (
        id             INTEGER PRIMARY KEY,
        card_id        INTEGER REFERENCES cards(id) ON DELETE SET NULL,
        knew           INTEGER NOT NULL,  -- 1 = kunne, 0 = kunne ikke
        first_in_round INTEGER NOT NULL,  -- 1 = første gang kortet kom opp i runden
        reviewed_at    TEXT NOT NULL      -- lokal tid, "2026-12-14T13:55:02"
    );
    CREATE INDEX reviews_by_time ON reviews(reviewed_at);
    CREATE INDEX reviews_by_card ON reviews(card_id);
    """,
    # 3: tellere for statistikk som ikke kan regnes ut fra de andre tabellene
    """
    CREATE TABLE counters (
        name  TEXT PRIMARY KEY,
        value INTEGER NOT NULL
    );
    -- Kort laget før denne versjonen: vi vet bare om dem som fortsatt finnes.
    INSERT INTO counters (name, value) SELECT 'cards_created', COUNT(*) FROM cards;
    """,
    # 4: innlesinger («Les inn»): hvor kortene kom fra
    """
    CREATE TABLE imports (
        id            INTEGER PRIMARY KEY,
        kind          TEXT NOT NULL,              -- 'paste', 'file' eller 'url'
        method        TEXT NOT NULL,              -- 'rules' eller modellnavnet, f.eks. 'claude-haiku-5-5'
        origin        TEXT NOT NULL DEFAULT '',   -- filsti eller URL ('' for innlimt tekst)
        title         TEXT NOT NULL DEFAULT '',
        input_tokens  INTEGER NOT NULL DEFAULT 0, -- forbruk hos Claude (0 for regler)
        output_tokens INTEGER NOT NULL DEFAULT 0,
        created_at    TEXT NOT NULL               -- lokal tid, "2026-12-27T19:05:00"
    );
    -- NULL for kort som er lagt til for hånd. Slettes innlesingen, beholdes kortene.
    ALTER TABLE cards ADD COLUMN import_id INTEGER REFERENCES imports(id) ON DELETE SET NULL;
    CREATE INDEX cards_by_import ON cards(import_id);
    """,
]
SCHEMA_VERSION = len(MIGRATIONS)


@dataclass(frozen=True)
class Deck:
    id: int
    name: str
    card_count: int
    missed_count: int = 0  # kort merket «kunne ikke»


@dataclass(frozen=True)
class Card:
    id: int
    deck_id: int
    front: str  # spørsmålet
    back: str  # svaret
    missed: bool = False  # merket «kunne ikke» (se `record_answer`)


@dataclass(frozen=True)
class Import:
    """Én innlesing («Les inn»): hvor kortene kom fra og hvordan de ble laget."""

    kind: str  # "paste" (limt inn), "file" eller "url"
    method: str  # "rules" (faste regler) eller modellnavnet, f.eks. "claude-haiku-5-5"
    origin: str = ""  # filsti eller URL
    title: str = ""  # f.eks. tittelen på PDF-en
    input_tokens: int = 0  # forbruk hos Claude
    output_tokens: int = 0
    # Fylles inn av databasen:
    id: int | None = None
    created_at: str = ""
    card_count: int = 0  # kort fra innlesingen som fortsatt finnes


class DeckNameTaken(ValueError):
    """Det finnes allerede en kortstokk med dette navnet."""


class Storage:
    def __init__(self, path: Path | str):
        """Åpner (eller lager) databasen i `path`. Bruk ":memory:" i tester."""
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path)
        self._db.execute("PRAGMA foreign_keys = ON")  # SQLite sjekker ikke REFERENCES uten denne
        self._migrate()

    def _migrate(self) -> None:
        """Kjør migreringene databasen mangler (alle, hvis den er ny)."""
        version = self._db.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise RuntimeError(f"Databasen er laget av en nyere versjon av flashkort (skjema {version}).")
        for number in range(version + 1, SCHEMA_VERSION + 1):
            # executescript() kjører hver setning for seg. BEGIN/COMMIT gjør hele
            # migreringen til én transaksjon: alt eller ingenting.
            try:
                self._db.executescript(
                    f"BEGIN; {MIGRATIONS[number - 1]} PRAGMA user_version = {number}; COMMIT;"
                )
            except sqlite3.Error:
                if self._db.in_transaction:
                    self._db.rollback()
                raise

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
        """Alle kortstokker i alfabetisk rekkefølge, med antall kort og «kunne ikke»-kort i hver."""
        rows = self._db.execute(
            """
            SELECT decks.id, decks.name, COUNT(cards.id), COALESCE(SUM(cards.missed), 0)
            FROM decks LEFT JOIN cards ON cards.deck_id = decks.id
            GROUP BY decks.id
            ORDER BY decks.name COLLATE NOCASE
            """
        )
        return [Deck(*row) for row in rows]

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
            with self._db:  # kortet og telleren, eller ingen av dem
                cursor = self._db.execute(
                    "INSERT INTO cards (deck_id, front, back) VALUES (?, ?, ?)",
                    (deck_id, front, back),
                )
                self._db.execute("UPDATE counters SET value = value + 1 WHERE name = 'cards_created'")
        except sqlite3.IntegrityError:  # brudd på REFERENCES: kortstokken finnes ikke
            raise ValueError(f"Fant ingen kortstokk med id {deck_id}.") from None
        return Card(id=cursor.lastrowid, deck_id=deck_id, front=front, back=back)

    def add_cards(self, deck_id: int, cards: list[tuple[str, str]], source: Import | None = None) -> list[Card]:
        """Legger til mange kort (forside, bakside) på én gang, f.eks. fra «Les inn».

        Alt eller ingenting: mangler ett kort tekst, eller finnes ikke kortstokken,
        lagres ingen av dem. Med `source` lagres også hvor kortene kom fra.
        """
        cleaned = [(front.strip(), back.strip()) for front, back in cards]
        if any(not front or not back for front, back in cleaned):
            raise ValueError("Alle kortene må ha tekst både på forsiden og baksiden.")
        if not cleaned:
            return []
        try:
            with self._db:  # innlesingen, kortene og telleren, eller ingenting
                import_id = None
                if source is not None:
                    import_id = self._db.execute(
                        """INSERT INTO imports (kind, method, origin, title, input_tokens, output_tokens, created_at)
                           VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (source.kind, source.method, source.origin, source.title,
                         source.input_tokens, source.output_tokens, datetime.now().isoformat(timespec="seconds")),
                    ).lastrowid
                added = []
                for front, back in cleaned:
                    cursor = self._db.execute(
                        "INSERT INTO cards (deck_id, front, back, import_id) VALUES (?, ?, ?, ?)",
                        (deck_id, front, back, import_id),
                    )
                    added.append(Card(id=cursor.lastrowid, deck_id=deck_id, front=front, back=back))
                self._db.execute(
                    "UPDATE counters SET value = value + ? WHERE name = 'cards_created'", (len(added),)
                )
        except sqlite3.IntegrityError:  # brudd på REFERENCES: kortstokken finnes ikke
            raise ValueError(f"Fant ingen kortstokk med id {deck_id}.") from None
        return added

    def update_card(self, card_id: int, front: str, back: str) -> Card:
        """Endrer teksten på et kort og gir tilbake det oppdaterte kortet."""
        front, back = front.strip(), back.strip()
        if not front or not back:
            raise ValueError("Kortet må ha tekst både på forsiden og baksiden.")
        with self._db:
            # RETURNING gir oss raden slik den ble lagret. fetchall() kjører spørringen helt ferdig før commit.
            rows = self._db.execute(
                f"UPDATE cards SET front = ?, back = ? WHERE id = ? RETURNING {_CARD_COLUMNS}",
                (front, back, card_id),
            ).fetchall()
        if not rows:
            raise ValueError(f"Fant ikke kort med id {card_id}.")
        return _card(rows[0])

    def delete_card(self, card_id: int) -> None:
        with self._db:
            cursor = self._db.execute("DELETE FROM cards WHERE id = ?", (card_id,))
        if cursor.rowcount == 0:
            raise ValueError(f"Fant ikke kort med id {card_id}.")

    def cards(self, deck_id: int, only_missed: bool = False) -> list[Card]:
        """Kortene i en kortstokk, i den rekkefølgen de ble lagt til.
        Med `only_missed=True` bare kortene som er merket «kunne ikke»."""
        rows = self._db.execute(
            f"SELECT {_CARD_COLUMNS} FROM cards WHERE deck_id = ? AND missed >= ? ORDER BY id",
            (deck_id, int(only_missed)),  # missed >= 0 gir alle, missed >= 1 bare de merkede
        )
        return [_card(row) for row in rows]

    # --- Svar ---

    def record_answer(self, card_id: int, knew: bool, first_in_round: bool, when: datetime | None = None) -> None:
        """Lagrer et svar under øving.

        Bare det første svaret på et kort i en runde endrer «kunne ikke»-merket:
        kunne du det med en gang, fjernes merket, ellers settes det. At du til slutt
        kunne et kort du bommet på, fjerner ikke merket (ellers ville en fullført
        runde alltid fjernet alle merkene). `when` kan settes i tester.
        """
        when = when or datetime.now()  # lokal tid, så dagen stemmer med klokka di
        try:
            with self._db:  # begge endringene, eller ingen
                self._db.execute(
                    "INSERT INTO reviews (card_id, knew, first_in_round, reviewed_at) VALUES (?, ?, ?, ?)",
                    (card_id, int(knew), int(first_in_round), when.isoformat(timespec="seconds")),
                )
                if first_in_round:
                    self._db.execute("UPDATE cards SET missed = ? WHERE id = ?", (int(not knew), card_id))
        except sqlite3.IntegrityError:  # brudd på REFERENCES: kortet finnes ikke
            raise ValueError(f"Fant ikke kort med id {card_id}.") from None


    # --- Innlesinger ---

    def imports(self) -> list[Import]:
        """Alle innlesingene, eldste først, med antall kort som fortsatt finnes fra hver."""
        rows = self._db.execute(
            """
            SELECT imports.id, kind, method, origin, title, input_tokens, output_tokens,
                   imports.created_at, COUNT(cards.id)
            FROM imports LEFT JOIN cards ON cards.import_id = imports.id
            GROUP BY imports.id
            ORDER BY imports.id
            """
        )
        return [
            Import(id=i, kind=kind, method=method, origin=origin, title=title, input_tokens=tokens_in,
                   output_tokens=tokens_out, created_at=created, card_count=count)
            for i, kind, method, origin, title, tokens_in, tokens_out, created, count in rows
        ]

    # --- Statistikk (regnes ut i stats.py) ---

    def study_days(self) -> list[date]:
        """Dagene (lokal dato) du har svart på minst ett kort, eldste først."""
        rows = self._db.execute("SELECT DISTINCT substr(reviewed_at, 1, 10) FROM reviews ORDER BY 1")
        return [date.fromisoformat(row[0]) for row in rows]

    def cards_practiced(self) -> int:
        """Kort øvd totalt. Bare første svar per kort per runde telles, så et kort
        du bommet på og så kunne, teller som ett."""
        return self._db.execute("SELECT COUNT(*) FROM reviews WHERE first_in_round = 1").fetchone()[0]

    def cards_created(self) -> int:
        """Kort laget totalt, også de som er slettet senere."""
        return self._db.execute("SELECT value FROM counters WHERE name = 'cards_created'").fetchone()[0]

    def card_count(self) -> int:
        """Antall kort som finnes nå, i alle kortstokkene."""
        return self._db.execute("SELECT COUNT(*) FROM cards").fetchone()[0]


_CARD_COLUMNS = "id, deck_id, front, back, missed"  # rekkefølgen _card() forventer


def _card(row: tuple) -> Card:
    """Gjør en databaserad (i rekkefølgen i _CARD_COLUMNS) om til et Card."""
    card_id, deck_id, front, back, missed = row
    return Card(id=card_id, deck_id=deck_id, front=front, back=back, missed=bool(missed))
