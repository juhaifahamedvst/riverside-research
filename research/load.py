"""Bring the papers from the files into the database. Run it as often as you like.

uv run python -m research.load 40000
A paper that's already there and hasn't changed isn't touched, so it keeps its embedding.
"""

import hashlib
import json
import re
import sys
from collections.abc import Callable
from itertools import batched
from pathlib import Path
from typing import Any

import psycopg

from research.clean import Paper
from research.embed import embedder
from research.settings import settings

ROOM = 480  # tokens in one piece, so that nothing falls off the end (the model sees 512)
SENTENCE = re.compile(r"(?<=[.!?؟])\s+")
FORGET = "DELETE FROM pieces USING papers p WHERE paper = p.id AND p.number = ANY(%s)"
SAVE = """
WITH one AS (
    INSERT INTO papers (number, title, authors, journal, year, link, language, fingerprint)
    VALUES (%(number)s, %(title)s, %(authors)s, %(journal)s, %(year)s, %(link)s, %(language)s,
            %(mark)s)
    ON CONFLICT (number) DO UPDATE SET title = EXCLUDED.title, authors = EXCLUDED.authors,
        journal = EXCLUDED.journal, year = EXCLUDED.year, link = EXCLUDED.link,
        language = EXCLUDED.language, fingerprint = EXCLUDED.fingerprint
    RETURNING id
)
INSERT INTO pieces (paper, part, language, body)
SELECT one.id, part, %(language)s, body
FROM one, unnest(%(bodies)s::text[]) WITH ORDINALITY AS cut (body, part)"""

COUNT = """
INSERT INTO word_counts
SELECT spoken, word, ndoc FROM unnest(ARRAY['en', 'ar']) AS spoken, ts_stat(
    format('SELECT words FROM pieces WHERE room IS NULL AND language = %L', spoken))"""


def fingerprint(paper: Paper) -> str:
    return hashlib.sha256(f"{paper['title']}\n{paper['summary']}".encode()).hexdigest()


def cut(title: str, text: str, length: Callable[[str], int], room: int = ROOM) -> list[str]:
    """Pieces that fit, each with the title on top. Nearly every summary is one single piece."""
    if length(f"{title}\n{text}") <= room:
        return [f"{title}\n{text}"]
    pieces, now = [], ""
    for sentence in SENTENCE.split(text):
        if now and length(f"{title}\n{now} {sentence}") > room:
            pieces.append(f"{title}\n{now}")
            now = ""
        now = f"{now} {sentence}".strip()
    return [*pieces, f"{title}\n{now}"]


def row(paper: Paper) -> dict[str, Any]:
    link = paper["link"] or f"https://doaj.org/article/{paper['number']}"
    bodies = cut(paper["title"], paper["summary"], embedder().length)
    return {**paper, "link": link, "mark": fingerprint(paper), "bodies": bodies}


def pick(folder: Path, wanted: int) -> list[Paper]:
    """Each paper once. All Arabic ones, then the newest English ones, until it's enough."""
    papers: dict[str, Paper] = {}
    for file in sorted(folder.glob("*.jsonl")):
        for line in file.open(encoding="utf-8"):
            paper: Paper = json.loads(line)
            # Some papers stand on two shelves, and thousands are listed twice with two numbers.
            papers.setdefault(paper["summary"], paper)
    order = sorted(papers.values(), key=lambda p: (p["language"] != "ar", -p["year"], p["number"]))
    return order[:wanted]


def count_words(db: psycopg.Connection[Any]) -> None:
    """In how many pieces does each word stand? The search asks for that (004_rare_words.sql)."""
    with db.transaction():
        db.execute("DELETE FROM word_counts")
        db.execute(COUNT)


def load(db: psycopg.Connection, papers: list[Paper]) -> dict[str, int]:
    known: dict[str, str] = dict(db.execute("SELECT number, fingerprint FROM papers").fetchall())
    fresh = [paper for paper in papers if known.get(paper["number"]) != fingerprint(paper)]
    changed = [paper["number"] for paper in fresh if paper["number"] in known]
    for some in batched(fresh, 500, strict=False):
        with db.transaction(), db.cursor() as cursor:  # if it stops, only the last few are missing
            cursor.execute(FORGET, (changed,))
            cursor.executemany(SAVE, [row(paper) for paper in some])
        print(".", end="", flush=True)
    same = len(papers) - len(fresh)
    return {"new": len(fresh) - len(changed), "changed": len(changed), "the same": same}


if __name__ == "__main__":
    with psycopg.connect(settings().database("night"), autocommit=True) as db:
        print("", load(db, pick(Path("data"), int(sys.argv[1]))))
        count_words(db)
        left = db.execute("SELECT count(*) FROM pieces WHERE embedding IS NULL").fetchone()
        print("pieces that wait for the night shift:", left and left[0])
