import psycopg
import pytest

from research.answer import best_sentences
from research.db import pool
from research.load import count_words
from research.search import BY_WORDS, as_reader, ask_for, search, together
from tests.conftest import put


def test_good_in_both_lists_beats_first_in_one():
    assert together([[1, 2, 3], [9, 2, 8]])[:2] == [2, 1]


def test_the_big_model_only_gets_the_sentences_that_fit():
    text = (
        "Cows eat grass. The flood was in 1911. It rained. Birds sing. The river rose. Eggs fell."
    )
    short = best_sentences("How high was the river in the flood?", text)
    assert "The river rose." in short and "The flood was in 1911." in short
    assert short.index("flood") < short.index("river")  # still in the old order
    assert len(short) < len(text)


def test_a_text_without_full_stops_gets_shorter_too():
    text = " ".join(["the birds sing in the trees"] * 40) + " the river rose by four metres"
    short = best_sentences("How much did the river rise?", text)
    assert "the river rose by four metres" in short
    assert len(short.split()) <= 90


def seen(question: str, rooms: list[str]) -> list[str]:
    with pool("helper").connection() as db:
        as_reader(db, rooms)
        return [paper.title for paper in search(db, question)]


@pytest.mark.stores
def test_a_rare_word_counts_more_than_two_common_ones(stores: psycopg.Connection):
    for number in range(8):
        put(stores, f"City {number}", "Streets and trees in a big city with many streets.")
    right = put(stores, "A bridge", "In Lillehammer, an old bridge is for bicycles now.")
    count_words(stores)
    asked = ask_for("What about the streets of the city of Lillehammer?")
    with pool("helper").connection() as db:
        as_reader(db, [])
        first = db.execute(BY_WORDS, asked).fetchall()[0]["id"]
    row = stores.execute("SELECT paper FROM pieces WHERE id = %s", (first,)).fetchone()
    assert row == (right,)


@pytest.mark.stores
def test_the_last_place_belongs_to_the_other_language(stores: psycopg.Connection):
    for number in range(8):
        put(stores, f"Heat {number}", "The temperature in Aswan is rising fast.")
    put(stores, "حرارة", "درجات الحرارة في أسوان", language="ar")
    found = seen("How fast is the temperature rising in Aswan?", [])
    assert len(found) == 5
    assert found[-1] == "حرارة"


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
