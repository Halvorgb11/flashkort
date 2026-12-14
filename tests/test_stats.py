from datetime import date, datetime

import pytest

from flashkort.stats import collect, streaks
from flashkort.storage import Storage

TODAY = date(2026, 12, 14)


def d(day: int, month: int = 12) -> date:
    return date(2026, month, day)


@pytest.mark.parametrize(
    "days, expected",
    [
        ([], (0, 0)),  # aldri øvd
        ([d(14)], (1, 1)),  # bare i dag
        ([d(13)], (1, 1)),  # bare i går: streaken lever til midnatt
        ([d(12)], (0, 1)),  # i forgårs: streaken er brutt
        ([d(12), d(13), d(14)], (3, 3)),  # tre dager på rad
        ([d(12), d(13)], (2, 2)),  # to dager, ikke øvd i dag ennå
        ([d(1), d(2), d(3), d(4), d(13), d(14)], (2, 4)),  # lengste rekke ligger lenger tilbake
        ([d(1), d(2), d(3), d(10)], (0, 3)),  # siste rekke er brutt
        ([d(14), d(13), d(13), d(12)], (3, 3)),  # rekkefølge og dubletter spiller ingen rolle
        ([d(30, 11), d(1), d(2)], (0, 3)),  # rekken går over månedsskiftet
    ],
)
def test_streaks(days, expected):
    assert streaks(days, TODAY) == expected


def test_streak_over_new_year():
    days = [date(2026, 12, 31), date(2027, 1, 1)]
    assert streaks(days, today=date(2027, 1, 1)) == (2, 2)


@pytest.fixture
def storage():
    s = Storage(":memory:")
    yield s
    s.close()


def test_collect_on_empty_database(storage):
    stats = collect(storage, today=TODAY)
    assert (stats.current_streak, stats.longest_streak, stats.practiced_today) == (0, 0, False)
    assert (stats.cards_practiced, stats.cards_created, stats.cards_now) == (0, 0, 0)


def test_collect(storage):
    deck = storage.create_deck("Spansk")
    hund = storage.add_card(deck.id, "hund", "perro")
    katt = storage.add_card(deck.id, "katt", "gato")
    fugl = storage.add_card(deck.id, "fugl", "pájaro")
    storage.delete_card(fugl.id)

    # I går: begge kortene, bom på hund (som så kom igjen). I dag: hund.
    yesterday = datetime(2026, 12, 13, 23, 59)
    storage.record_answer(hund.id, knew=False, first_in_round=True, when=yesterday)
    storage.record_answer(katt.id, knew=True, first_in_round=True, when=yesterday)
    storage.record_answer(hund.id, knew=True, first_in_round=False, when=yesterday)  # teller ikke
    storage.record_answer(hund.id, knew=True, first_in_round=True, when=datetime(2026, 12, 14, 0, 1))

    stats = collect(storage, today=TODAY)
    assert (stats.current_streak, stats.longest_streak, stats.practiced_today) == (2, 2, True)
    assert stats.cards_practiced == 3
    assert stats.cards_created == 3  # fugl er slettet, men ble laget
    assert stats.cards_now == 2


def test_history_survives_deleting_the_deck(storage):
    deck = storage.create_deck("Spansk")
    hund = storage.add_card(deck.id, "hund", "perro")
    storage.record_answer(hund.id, knew=True, first_in_round=True, when=datetime(2026, 12, 14, 12, 0))
    storage.delete_deck(deck.id)

    stats = collect(storage, today=TODAY)
    assert stats.current_streak == 1  # svaret er beholdt, bare uten kort
    assert stats.cards_practiced == 1
    assert stats.cards_created == 1
    assert stats.cards_now == 0
