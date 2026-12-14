"""Statistikk: streak (dager på rad du har øvd), kort øvd og kort laget.

Ren Python uten Qt. `streaks` regner bare på en liste med datoer, så den er
lett å teste. Tallene hentes fra `Storage`. Et «svar» er når du trykker
«Kunne» eller «Kunne ikke» under øving.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from flashkort.storage import Storage


@dataclass(frozen=True)
class Stats:
    current_streak: int  # dager på rad med øving, fram til i dag (eller i går)
    longest_streak: int  # lengste rekke av dager på rad noensinne
    practiced_today: bool
    cards_practiced: int  # kort øvd totalt (hvert kort telles én gang per runde)
    cards_created: int  # kort laget totalt, også de som er slettet senere
    cards_now: int  # kort som finnes nå


def streaks(days: Iterable[date], today: date) -> tuple[int, int]:
    """Gir (nåværende streak, lengste streak) i dager.

    En streak er dager på rad der du har øvd. Den nåværende teller fortsatt
    hvis siste øvingsdag var i går: du har resten av i dag på å holde den i live.
    """
    longest = run = 0
    previous: date | None = None
    for day in sorted(set(days)):
        if previous is not None and day - previous == timedelta(days=1):
            run += 1  # dagen etter forrige øvingsdag: rekken fortsetter
        else:
            run = 1  # første dag, eller et hull: ny rekke
        longest = max(longest, run)
        previous = day
    alive = previous is not None and previous >= today - timedelta(days=1)
    return (run if alive else 0), longest


def collect(storage: Storage, today: date | None = None) -> Stats:
    """Henter all statistikken. `today` kan settes i tester."""
    today = today or date.today()  # lokal dato
    days = storage.study_days()
    current, longest = streaks(days, today)
    return Stats(
        current_streak=current,
        longest_streak=longest,
        practiced_today=today in days,
        cards_practiced=storage.cards_practiced(),
        cards_created=storage.cards_created(),
        cards_now=storage.card_count(),
    )
