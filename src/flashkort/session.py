"""Én øvingsrunde: kortene i tilfeldig rekkefølge, ett om gangen.

Kortene står i en kø. For hvert kort sier du om du kunne det:
- «Kunne»: kortet er ferdig for denne runden.
- «Kunne ikke»: kortet legges bakerst i køen og kommer igjen senere.
Runden er ferdig når du har kunnet alle kortene.

Ren Python uten Qt, så logikken kan testes alene. Grensesnittet (`study_view.py`)
spør bare runden om hvilket kort som vises nå, og forteller hva du svarte.
"""

import random
from collections import deque

from flashkort.storage import Card


class StudySession:
    def __init__(self, cards: list[Card], rng: random.Random | None = None):
        """`rng` kan settes i tester for å få samme stokking hver gang."""
        shuffled = list(cards)  # kopi, så vi ikke stokker om listen vi fikk
        (rng or random).shuffle(shuffled)
        self._cards = shuffled  # alle kortene i runden
        self._queue = deque(shuffled)  # kø: vi tar fra starten og legger bakerst
        self.total = len(shuffled)
        self.known = 0  # kort du har svart «Kunne» på (hvert kort telles én gang)
        self._missed_ids: set[int] = set()  # kort du har svart «Kunne ikke» på minst én gang

    @property
    def done(self) -> bool:
        return not self._queue

    @property
    def current(self) -> Card:
        if self.done:
            raise IndexError("Runden er ferdig, det er ingen flere kort.")
        return self._queue[0]

    @property
    def current_was_missed(self) -> bool:
        """Har du bommet på kortet som vises nå tidligere i runden?"""
        return not self.done and self.current.id in self._missed_ids

    @property
    def missed_count(self) -> int:
        """Antall forskjellige kort du har bommet på minst én gang."""
        return len(self._missed_ids)

    def missed_cards(self) -> list[Card]:
        """Kortene du har bommet på minst én gang i runden."""
        return [card for card in self._cards if card.id in self._missed_ids]

    @property
    def first_try_count(self) -> int:
        """Antall kort du kunne på første forsøk. Gir bare mening når runden er ferdig."""
        return self.total - self.missed_count

    def replace_card(self, card: Card) -> None:
        """Bytt ut kortet med samme id med en ny versjon, f.eks. etter redigering.
        Plassen i køen og om du har bommet på det, er uendret."""
        self._cards = [card if c.id == card.id else c for c in self._cards]
        self._queue = deque(card if c.id == card.id else c for c in self._queue)

    def answer(self, knew: bool) -> None:
        """Registrer svaret på kortet som vises nå, og gå videre."""
        card = self._queue.popleft()  # gir IndexError hvis runden er ferdig
        if knew:
            self.known += 1
        else:
            self._missed_ids.add(card.id)
            self._queue.append(card)  # bakerst i køen, så det kommer igjen
