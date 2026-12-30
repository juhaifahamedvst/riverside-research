"""Part one of the exam: is the right paper among the five? No big model, so it takes seconds.

uv run python -m exam.find practice
"""

import sys
from collections import defaultdict

from exam.questions import questions
from research.db import pool
from research.search import BEST, BY_MEANING, BY_WORDS, as_reader, ask_for, search


def main(name: str) -> None:
    hits: dict[str, dict[str, list[bool]]] = defaultdict(lambda: defaultdict(list))
    with pool("helper").connection() as db:
        as_reader(db, [])
        for one in questions(name):
            if one.paper is None:
                continue
            row = db.execute(
                "SELECT id, language FROM papers WHERE number = %s", (one.paper,)
            ).fetchone()
            assert row, f"{one.id}: the paper isn't in the library"
            pieces = {
                r["id"] for r in db.execute("SELECT id FROM pieces WHERE paper = %s", (row["id"],))
            }
            asked = ask_for(one.question)
            for way, sql in (("meaning", BY_MEANING), ("words", BY_WORDS)):
                first = [r["id"] for r in db.execute(sql, asked)][:BEST]
                hits[one.kind][way].append(bool(pieces & set(first)))
            both = [found.paper for found in search(db, one.question)]
            hits[one.kind]["the five"].append(row["id"] in both)
            if row["id"] not in both:  # how near was it, among the papers of its own language?
                near = db.execute(BY_MEANING, asked | {"language": row["language"]})
                order = [r["id"] in pieces for r in near]
                place = order.index(True) + 1 if True in order else "none of the first ten"
                print(f"  {one.id} missed ({row['language']}, place {place}): {one.question}")
    print(f"{'':7}{'meaning':>9}{'words':>9}{'the five':>9}")
    for kind, ways in hits.items():
        print(f"{kind:7}" + "".join(f"{sum(w):>6}/{len(w)}" for w in ways.values()))


if __name__ == "__main__":
    main(sys.argv[1])
