"""Part two of the exam: ask everything, and compare with the facts. Ends with 1 if it fails.

uv run python -m exam.run practice          all questions
uv run python -m exam.run practice P01 P07  only these
"""

import json
import sys
from collections import Counter
from pathlib import Path

from exam.questions import Question, questions
from research.answer import ask
from research.guard import plain

RIGHT = 0.6  # at least this share of the answerable questions
WRONG = 1  # at most so many wrong answers on the screen, of all questions together


def judge(one: Question, answer: str) -> str:
    if not answer:
        return "no answer"
    if one.paper and any(f" {plain(fact)}" in f" {plain(answer)}" for fact in one.facts):
        return "right"
    return "WRONG"


def main(name: str, only: list[str]) -> int:
    rows, marks = [], Counter[str]()
    for one in questions(name):
        if only and one.id not in only:
            continue
        result = ask(one.question, [])
        mark = judge(one, result["answer"])
        if one.paper is None and mark == "no answer":
            mark = "rightly nothing"
        marks[mark] += 1
        print(f"{one.id} {one.kind:6}{mark:16}{result['seconds']:4.0f} s  {result['reason']}")
        rows.append({"id": one.id, "mark": mark, "question": one.question, "facts": one.facts}
                    | {k: result[k] for k in ("answer", "quotes", "reason", "seconds")}
                    | {"papers": [paper["title"] for paper in result["papers"]]})  # fmt: skip
    folder = Path("traces")
    folder.mkdir(exist_ok=True)
    with (folder / f"exam-{name}.json").open("w", encoding="utf-8") as file:
        json.dump(rows, file, ensure_ascii=False, indent=1)  # read them. Every single one
    answerable = marks["right"] + marks["no answer"] + marks["WRONG"]
    passed = marks["right"] >= RIGHT * answerable and marks["WRONG"] <= WRONG
    print(dict(marks), "PASSED" if passed else "NOT PASSED")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2:]))
