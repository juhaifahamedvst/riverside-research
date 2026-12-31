"""The exam questions. Each one was written by hand, from a paper that somebody had read.

practice.jsonl: look at these as often as you like, and improve the program with them.
held_out.jsonl: only for the end. Whoever tunes with these only cheats themselves.
"""

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Question:
    id: str
    kind: str  # "en", "ar", "ar>en" (Arabic question, English paper), "en>ar", or "none"
    question: str
    paper: str | None  # DOAJ's number of a paper that has the answer
    facts: list[str]  # one of these must be in a right answer


def questions(name: str) -> list[Question]:
    lines = Path(__file__).with_name(f"{name}.jsonl").read_text(encoding="utf-8").splitlines()
    return [Question(**json.loads(line)) for line in lines]
