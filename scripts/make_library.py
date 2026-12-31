"""Make the small library for the pipeline: all papers from the exam, and others by chance.

uv run python -m scripts.make_library
"""

import gzip
import json
import random
from pathlib import Path

from exam.questions import questions
from exam.small_library import FILE
from research.load import pick

EACH = {"en": 820, "ar": 150}


def main() -> None:
    papers = pick(Path("data"), 40_000)
    needed = {one.paper for name in ("practice", "held_out") for one in questions(name)}
    dice = random.Random(86)  # noqa: S311  the same library each time
    some = [paper for paper in papers if paper["number"] in needed]
    for language, count in EACH.items():
        others = [p for p in papers if p["language"] == language and p["number"] not in needed]
        some += dice.sample(others, count)
    dice.shuffle(some)
    with gzip.open(FILE, "wt", encoding="utf-8", newline="\n") as file:
        file.writelines(json.dumps(paper, ensure_ascii=False) + "\n" for paper in some)
    print(f"{len(some)} papers, {FILE.stat().st_size // 1000} KB")


if __name__ == "__main__":
    main()
