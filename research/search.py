"""Find the pieces that may answer a question: by meaning and by words, then both together.

uv run python -m research.search "How do bees react to pesticides?"
"""

import sys
from dataclasses import dataclass
from typing import Any

import psycopg
from pgvector import HalfVector
from psycopg.rows import DictRow

from research.clean import language, spell
from research.db import pool
from research.embed import embedder

EACH = 10  # so many from each list
BEST = 5  # so many go on to the model
OTHER = {"en": "ar", "ar": "en"}

BY_MEANING = """
SELECT id FROM pieces WHERE embedding IS NOT NULL AND language = %(language)s
ORDER BY embedding <=> %(vector)s LIMIT %(each)s"""
# The six rarest words of the question, and each one counts more the rarer it is. (PostgreSQL's own
# ranking doesn't know which words are rare. For it, "city" is worth as much as "Lillehammer".)
BY_WORDS = """
WITH asked AS (
    SELECT quote_literal(one)::tsquery AS word,
           ln(greatest((SELECT count(*) FROM papers), 2) / coalesce(pieces, 1)::numeric) AS weight
    FROM unnest(tsvector_to_array(to_tsvector(%(dictionary)s::regconfig, %(text)s))) AS one
    LEFT JOIN word_counts c ON c.word = one AND c.language = %(language)s
    ORDER BY weight DESC LIMIT 6
)
SELECT p.id FROM pieces p JOIN asked ON p.words @@ asked.word
WHERE p.language = %(language)s AND asked.weight > 0
GROUP BY p.id ORDER BY sum(asked.weight) DESC, p.id LIMIT %(each)s"""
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


def together(lists: list[list[int]], k: int = 60) -> list[int]:
    """Reciprocal rank fusion (Chapter 66): only the places count, never the scores."""
    points: dict[int, float] = {}
    for one in lists:
        for place, piece in enumerate(one, start=1):
            points[piece] = points.get(piece, 0) + 1 / (k + place)
    return sorted(points, key=lambda piece: (-points[piece], piece))


def ask_for(question: str) -> dict[str, Any]:
    """One question, once as numbers and once as words."""
    spoken = "ar" if language(question) == "ar" else "en"
    return {
        "vector": HalfVector(embedder().question(question)),
        "text": spell(question),
        "language": spoken,
        "dictionary": {"ar": "arabic", "en": "english"}[spoken],
        "each": EACH,
    }


def search(db: psycopg.Connection[DictRow], question: str, best: int = BEST) -> list[Found]:
    """The rights are already set on this connection. The database hides everything else.

    The last place belongs to the other language. Without that, the few Arabic papers drown among
    the English ones: the model finds texts in the question's own language a little bit closer.
    """
    asked = ask_for(question)
    other = asked | {"language": OTHER[asked["language"]]}
    own = [[row["id"] for row in db.execute(sql, asked)] for sql in (BY_MEANING, BY_WORDS)]
    far = [row["id"] for row in db.execute(BY_MEANING, other)]
    found = only_once(db, together(own), best - 1) + only_once(db, far, 1)
    return found if len(found) == best else only_once(db, together([*own, far]), best)


def only_once(db: psycopg.Connection[DictRow], order: list[int], best: int) -> list[Found]:
    """From each paper, only the best piece. Or one long paper would take all the places."""
    rows = {row["piece"]: row for row in db.execute(SHOW, (order,))}
    found: dict[int, Found] = {}
    for piece in order:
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
            print(f"{number}. {one.title} ({one.year or 'no year'})")
