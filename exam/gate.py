"""Count the marks, and say yes or no. Ends with 1 if this version stays at home.

uv run python -m exam.gate practice
"""

import json
import sys
from collections import Counter

from exam.questions import questions
from exam.run import RESULTS

RIGHT = 0.6  # at least this share of the questions that have an answer
WRONG = 1  # at most so many wrong answers on the screen, of all questions together


def main(name: str) -> int:
    rows = [
        json.loads(line)
        for file in sorted(RESULTS.rglob(f"exam-{name}-*.jsonl"))
        for line in file.open(encoding="utf-8")
    ]
    asked = questions(name)
    marks = Counter(row["mark"] for row in rows)
    for mark in ("right", "no answer", "rightly nothing", "WRONG"):
        ids = " ".join(sorted(row["id"] for row in rows if row["mark"] == mark))
        print(f"{marks[mark]:3} {mark:16}{ids}")
    missing = {one.id for one in asked} - {row["id"] for row in rows}
    if missing:  # a part that fell over isn't a good result
        print("never asked:", " ".join(sorted(missing)))
    answerable = sum(one.paper is not None for one in asked)
    passed = not missing and marks["right"] >= RIGHT * answerable and marks["WRONG"] <= WRONG
    print(f"{marks['right']} of {answerable} right:", "PASSED" if passed else "NOT PASSED")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
