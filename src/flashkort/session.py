"""Én øvingsrunde: kortene i tilfeldig rekkefølge, ett om gangen.

Ren Python uten Qt, så logikken kan testes alene. Grensesnittet (`study_view.py`)
spør bare runden om hvilket kort som vises nå, og sier fra når du går videre.
"""

import random

from flashkort.storage import Card


class StudySession:
    def __init__(self, cards: list[Card], rng: random.Random | None = None):
        """`rng` kan settes i tester for å få samme stokking hver gang."""
        self._cards = list(cards)  # kopi, så vi ikke stokker om listen vi fikk
        (rng or random).shuffle(self._cards)
        self._index = 0

    @property
    def total(self) -> int:
        return len(self._cards)

    @property
    def position(self) -> int:
        """Nummeret på kortet som vises nå, fra 1 (brukes i «Kort 3 av 10»)."""
        return self._index + 1

    @property
    def done(self) -> bool:
        return self._index >= len(self._cards)

    @property
    def current(self) -> Card:
        if self.done:
            raise IndexError("Runden er ferdig, det er ingen flere kort.")
        return self._cards[self._index]

    def next(self) -> None:
        """Gå videre til neste kort."""
        if not self.done:
            self._index += 1
