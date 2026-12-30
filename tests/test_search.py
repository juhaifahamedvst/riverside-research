import psycopg
import pytest

from research.db import pool
from research.search import any_word, as_reader, search, together
from tests.conftest import put


def test_good_in_both_lists_beats_first_in_one():
    assert together([[1, 2, 3], [9, 2, 8]], best=2) == [2, 1]


def test_any_word():
    assert any_word("Do bees like (blue) flowers?") == "Do or bees or like or blue or flowers"


def seen(question: str, rooms: list[str]) -> list[str]:
    with pool("helper").connection() as db:
        as_reader(db, rooms)
        return [paper.title for paper in search(db, question)]


@pytest.mark.stores
def test_a_reading_room_is_closed_for_everybody_else(stores: psycopg.Connection):
    put(stores, "Floods of the river", "The river flooded the old town in the spring of 1911.")
    put(stores, "Secret plan", "The river gets a new wall in the old town.", room="rivers")
    assert seen("river in the old town", ["rivers"]) == ["Floods of the river", "Secret plan"]
    assert seen("river in the old town", ["poems"]) == ["Floods of the river"]
    assert seen("river in the old town", []) == ["Floods of the river"]


@pytest.mark.stores
def test_forgetting_to_say_who_asks_shows_only_public_papers(stores: psycopg.Connection):
    put(stores, "Secret plan", "The river gets a new wall.", room="rivers")
    with pool("helper").connection() as db:
        assert search(db, "river wall") == []


@pytest.mark.stores
def test_the_door_cannot_read_the_pieces(stores: psycopg.Connection):
    with pool("door").connection() as db, pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute("SELECT * FROM pieces")
