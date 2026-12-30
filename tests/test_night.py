import threading

import psycopg
import pytest

from research import load, tasks
from research.clean import Paper
from research.migrate import migrate
from tests.conftest import empty_database

pytestmark = pytest.mark.stores


def papers(count: int, ending: str = "") -> list[Paper]:
    text = "The river rose in the night and the people of the town went up."
    return [
        Paper(number=str(n), title=f"Paper {n}", summary=text + ending, authors=[], journal="J",
              year=2020, doi="", link="", subject="places", language="en")
        for n in range(count)
    ]  # fmt: skip


def left(db: psycopg.Connection) -> int:
    row = db.execute("SELECT count(*) FROM pieces WHERE embedding IS NULL").fetchone()
    return row[0] if row else -1


def test_the_first_day_in_its_real_order():
    """First the tables, then the papers, and the search index only at the end."""
    owner = empty_database("research_first_day")
    assert migrate(owner, last=3)[-1] == "003_rare_words.sql"
    with psycopg.connect(owner, autocommit=True) as db:
        load.load(db, papers(5))
        load.count_words(db)
    assert migrate(owner) == ["004_search_index.sql"]
    assert migrate(owner) == []


def test_loading_twice_changes_nothing(stores: psycopg.Connection):
    assert load.load(stores, papers(5))["new"] == 5
    assert tasks.embed_some() == 5
    assert load.load(stores, papers(5)) == {"new": 0, "changed": 0, "the same": 5}
    assert left(stores) == 0


def test_a_changed_paper_goes_back_to_the_night_shift(stores: psycopg.Connection):
    load.load(stores, papers(5))
    tasks.embed_some()
    changed = papers(5)[:4] + papers(5, " Nobody was hurt.")[4:]
    assert load.load(stores, changed)["changed"] == 1
    assert left(stores) == 1


def test_two_workers_never_take_the_same_piece(stores: psycopg.Connection):
    load.load(stores, papers(60))
    done: list[int] = []
    both = [threading.Thread(target=lambda: done.append(tasks.embed_some(30))) for _ in range(2)]
    [one.start() for one in both]
    [one.join() for one in both]
    assert done == [30, 30]
    assert left(stores) == 0


def test_a_crash_loses_nothing(stores: psycopg.Connection, monkeypatch: pytest.MonkeyPatch):
    load.load(stores, papers(5))
    with monkeypatch.context() as broken:
        broken.setattr(tasks, "HalfVector", lambda _: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            tasks.embed_some()
    assert left(stores) == 5
    assert tasks.embed_some() == 5
