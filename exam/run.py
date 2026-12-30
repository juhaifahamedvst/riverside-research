"""Part two of the exam: ask everything, and write down each answer.

uv run python -m exam.run practice        all questions, one after the other
uv run python -m exam.run practice 2/4    the second quarter, for four computers side by side
uv run python -m exam.run practice P07    only this one
Afterwards, exam/gate.py counts and decides.
"""

import json
import sys
from pathlib import Path
from typing import Any

from exam.questions import Question, questions
from research.answer import ask
from research.guard import plain

RESULTS = Path("traces")


def judge(one: Question, answer: str) -> str:
    if not answer:
        return "no answer" if one.paper else "rightly nothing"
    if one.paper and any(f" {plain(fact)}" in f" {plain(answer)}" for fact in one.facts):
        return "right"
    return "WRONG"


def choose(name: str, which: str) -> list[Question]:
    everything = questions(name)
    if "/" in which:
        part, of = map(int, which.split("/"))
        return everything[part - 1 :: of]
    return [one for one in everything if which in ("", one.id)]


def main(name: str, which: str = "") -> None:
    RESULTS.mkdir(exist_ok=True)
    file = RESULTS / f"exam-{name}-{which.replace('/', 'of') or 'all'}.jsonl"
    with file.open("w", encoding="utf-8") as out:
        for one in choose(name, which):
            result = ask(one.question, [])
            mark = judge(one, result["answer"])
            row: dict[str, Any] = {
                "id": one.id,
                "kind": one.kind,
                "mark": mark,
                "question": one.question,
            }
            row |= {key: result[key] for key in ("answer", "quotes", "reason", "raw", "seconds")}
            row["papers"] = [paper["title"] for paper in result["papers"]]
            print(json.dumps(row, ensure_ascii=False), file=out, flush=True)  # a crash costs one
            print(f"{one.id} {one.kind:6}{mark:16}{result['seconds']:4.0f} s  {result['reason']}")


if __name__ == "__main__":
    main(*sys.argv[1:])
