"""Find the pieces that may answer a question: by meaning and by words, then both together.

uv run python -m research.search "How do bees react to pesticides?"
"""

import re
import sys
from dataclasses import dataclass
from typing import Any

import psycopg
from pgvector import HalfVector
from psycopg.rows import DictRow

from research.clean import language, spell
from research.db import pool
from research.embed import embedder

EACH = 20  # so many from each list
BEST = 5  # so many go on to the model

BY_MEANING = """
SELECT id FROM pieces WHERE embedding IS NOT NULL
ORDER BY embedding <=> %(vector)s LIMIT %(each)s"""
BY_WORDS = """
SELECT id FROM pieces, websearch_to_tsquery(%(dictionary)s::regconfig, %(text)s) AS asked
WHERE words @@ asked AND language = %(language)s
ORDER BY ts_rank_cd(words, asked, 1) DESC, id LIMIT %(each)s"""
SHOW = """
SELECT p.id AS piece, p.body, p.page, a.id AS paper, a.title, a.authors, a.journal, a.year,
       a.link, a.language, a.room
FROM pieces p JOIN papers a ON a.id = p.paper WHERE p.id = ANY(%s)"""


@dataclass(frozen=True)
class Found:
    piece: int
    paper: int
    title: str
    text: str
    authors: list[str]
    journal: str
    year: int
    link: str
    language: str
    page: int | None
    room: str | None


def together(lists: list[list[int]], best: int, k: int = 60) -> list[int]:
    """Reciprocal rank fusion (Chapter 66): only the places count, never the scores."""
    points: dict[int, float] = {}
    for one in lists:
        for place, piece in enumerate(one, start=1):
            points[piece] = points.get(piece, 0) + 1 / (k + place)
    return sorted(points, key=lambda piece: (-points[piece], piece))[:best]


def any_word(question: str) -> str:
    """'bees and pesticides' becomes 'bees or and or pesticides'. PostgreSQL drops the 'and'."""
    return " or ".join(re.findall(r"\w{2,}", question))


def ask_for(question: str) -> dict[str, Any]:
    """One question, once as numbers and once as words."""
    spoken = "ar" if language(question) == "ar" else "en"
    return {
        "vector": HalfVector(embedder().question(question)),
        "text": any_word(spell(question)),
        "language": spoken,
        "dictionary": {"ar": "arabic", "en": "english"}[spoken],
        "each": EACH,
    }


def search(db: psycopg.Connection[DictRow], question: str, best: int = BEST) -> list[Found]:
    """The rights are already set on this connection. The database hides everything else."""
    asked = ask_for(question)
    lists = [[row["id"] for row in db.execute(sql, asked)] for sql in (BY_MEANING, BY_WORDS)]
    order = together(lists, best * 3)
    rows = {row["piece"]: row for row in db.execute(SHOW, (order,))}
    found: dict[int, Found] = {}
    for piece in order:  # only the best piece of each paper
        row = rows[piece]
        text = row["body"].split("\n", 1)[1]
        found.setdefault(row["paper"], Found(text=text, **{k: row[k] for k in row if k != "body"}))
    return list(found.values())[:best]


def as_reader(db: psycopg.Connection[DictRow], rooms: list[str]) -> None:
    """From here to the end of the transaction, this connection sees what these rooms may see."""
    db.execute("SELECT set_config('app.rooms', %s, true)", (",".join(rooms),))


if __name__ == "__main__":
    with pool("helper").connection() as db:
        as_reader(db, [])
        for number, one in enumerate(search(db, " ".join(sys.argv[1:])), start=1):
            print(f"{number}. {one.title} ({one.year})")
