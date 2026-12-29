import random

import pytest

from flashkort.session import StudySession
from flashkort.storage import Card


def make_cards(n: int) -> list[Card]:
    return [Card(id=i, deck_id=1, front=f"spørsmål {i}", back=f"svar {i}") for i in range(n)]


def test_knowing_every_card_goes_through_each_once():
    cards = make_cards(5)
    session = StudySession(cards, rng=random.Random(1))
    seen = []
    while not session.done:
        seen.append(session.current)
        session.answer(knew=True)
    assert sorted(seen, key=lambda c: c.id) == cards
    assert (session.known, session.first_try_count, session.missed_count) == (5, 5, 0)


def test_missed_card_comes_back_after_the_others():
    session = StudySession(make_cards(3), rng=random.Random(1))
    first = session.current
    session.answer(knew=False)
    order = []
    while not session.done:
        order.append(session.current)
        session.answer(knew=True)
    assert len(order) == 3
    assert order[-1] == first  # bommet kort kommer sist


def test_card_can_be_missed_several_times_but_counts_once():
    session = StudySession(make_cards(1))
    session.answer(knew=False)
    assert session.current_was_missed
    session.answer(knew=False)
    session.answer(knew=True)
    assert session.done
    assert (session.known, session.missed_count, session.first_try_count) == (1, 1, 0)


def test_current_was_missed_only_for_repeated_cards():
    session = StudySession(make_cards(2), rng=random.Random(1))
    assert not session.current_was_missed
    session.answer(knew=False)
    assert not session.current_was_missed  # nytt kort
    session.answer(knew=True)
    assert session.current_was_missed  # det bommede kortet er tilbake


def test_shuffles_without_changing_the_callers_list():
    cards = make_cards(20)
    original = list(cards)
    session = StudySession(cards, rng=random.Random(1))
    order = []
    while not session.done:
        order.append(session.current)
        session.answer(knew=True)
    assert cards == original  # listen vi sendte inn er urørt
    assert order != original  # 20 kort i samme rekkefølge etter stokking er (nesten) umulig


def test_empty_session_is_done_and_has_no_current_card():
    session = StudySession([])
    assert session.done
    assert not session.current_was_missed
    with pytest.raises(IndexError):
        session.current  # noqa: B018 – å lese egenskapen skal kaste
    with pytest.raises(IndexError):
        session.answer(knew=True)


def test_missed_cards():
    cards = make_cards(4)
    session = StudySession(cards, rng=random.Random(1))
    missed = set()
    for knew in [False, True, False, True]:  # bom på første og tredje kort
        if not knew:
            missed.add(session.current.id)
        session.answer(knew)
    assert {c.id for c in session.missed_cards()} == missed


def test_replace_card_keeps_place_and_missed_status():
    cards = make_cards(3)
    session = StudySession(cards, rng=random.Random(1))
    missed = session.current
    session.answer(knew=False)  # bakerst i køen
    fixed = Card(id=missed.id, deck_id=1, front="rettet", back="svar")
    session.replace_card(fixed)

    order = []
    while not session.done:
        order.append(session.current)
        session.answer(knew=True)
    assert order[-1] == fixed  # fortsatt bakerst, med ny tekst
    assert session.missed_cards() == [fixed]
