"""Do we need an index for the vectors? Try it on a copy, and count what gets lost.

uv run python -m scripts.try_index
It compares the exact search with an HNSW index for all, and with one index for each language.
"""

import statistics
import time
from typing import Any

import psycopg
from pgvector import HalfVector
from pgvector.psycopg import register_vector

from exam.questions import questions
from research.embed import embedder
from research.settings import settings

COPY = """DROP TABLE IF EXISTS try_pieces;
CREATE TABLE try_pieces AS SELECT id, language, embedding FROM pieces WHERE embedding IS NOT NULL"""
NEAR = """SELECT id FROM try_pieces WHERE language = '{}' ORDER BY embedding <=> %s LIMIT 10"""
HNSW = "CREATE INDEX ON try_pieces USING hnsw (embedding halfvec_cosine_ops)"


def look(db: psycopg.Connection[Any], asked: list[HalfVector]) -> tuple[list[set[int]], float]:
    """The ten nearest pieces for each question, in both languages."""
    found, times = [], []
    for vector in asked:
        for language in ("en", "ar"):
            started = time.perf_counter()
            rows = db.execute(NEAR.format(language), (vector,)).fetchall()
            times.append((time.perf_counter() - started) * 1000)
            found.append({number for (number,) in rows})
    return found, statistics.median(times)


def main() -> None:
    asked = [HalfVector(embedder().question(one.question)) for one in questions("practice")]
    with psycopg.connect(settings().database("owner"), autocommit=True) as db:
        register_vector(db)
        db.execute(COPY)
        exact, speed = look(db, asked)
        print(f"{'exact, no index':24}{speed:5.1f} ms   100% of the right ones")
        db.execute("SET maintenance_work_mem = '512MB'")
        both = [f"{HNSW} WHERE language = '{language}'" for language in ("en", "ar")]
        for name, indexes in (("one index", [HNSW]), ("one for each language", both)):
            db.execute("DROP INDEX IF EXISTS try_pieces_embedding_idx")
            started = time.perf_counter()
            for index in indexes:
                db.execute(index)
            built = time.perf_counter() - started
            db.execute("ANALYZE try_pieces")
            near, speed = look(db, asked)
            kept = sum(len(a & b) for a, b in zip(exact, near, strict=True))
            share = kept / sum(map(len, exact))
            print(
                f"{name:24}{speed:5.1f} ms   {share:4.0%} of the right ones, built in {built:.0f} s"
            )
        db.execute("DROP TABLE try_pieces")


if __name__ == "__main__":
    main()
