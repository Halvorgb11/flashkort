import random

import pytest

from flashkort.session import StudySession
from flashkort.storage import Card


def make_cards(n: int) -> list[Card]:
    return [Card(id=i, deck_id=1, front=f"spørsmål {i}", back=f"svar {i}") for i in range(n)]


def test_goes_through_every_card_once():
    cards = make_cards(5)
    session = StudySession(cards, rng=random.Random(1))
    seen = []
    while not session.done:
        seen.append(session.current)
        session.next()
    assert sorted(seen, key=lambda c: c.id) == cards


def test_position_and_total():
    session = StudySession(make_cards(3))
    assert (session.position, session.total) == (1, 3)
    session.next()
    assert (session.position, session.total) == (2, 3)


def test_shuffles_without_changing_the_callers_list():
    cards = make_cards(20)
    original = list(cards)
    session = StudySession(cards, rng=random.Random(1))
    order = []
    while not session.done:
        order.append(session.current)
        session.next()
    assert cards == original  # listen vi sendte inn er urørt
    assert order != original  # 20 kort i samme rekkefølge etter stokking er (nesten) umulig


def test_empty_session_is_done_and_has_no_current_card():
    session = StudySession([])
    assert session.done
    with pytest.raises(IndexError):
        session.current


def test_next_after_the_end_does_nothing():
    session = StudySession(make_cards(1))
    session.next()
    session.next()
    assert session.done
