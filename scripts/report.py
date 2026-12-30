"""Friday's report from the traces: how fast, how much, how often without an answer?

uv run python -m scripts.report traces/*.jsonl
"""

import glob
import json
import sys
from collections import Counter, defaultdict
from statistics import quantiles
from typing import Any

IN, OUT = 0.10, 0.50  # dollars for a million tokens, a small cloud model (December 2026)
SERVER = 60.0  # dollars a month for a rented server with 8 cores and 32 GB. Put your own price in


def rows(patterns: list[str]) -> list[dict[str, Any]]:
    files = [file for pattern in patterns for file in glob.glob(pattern)]
    return [json.loads(line) for file in files for line in open(file, encoding="utf-8")]


def half_and_most(seconds: list[float]) -> str:
    if len(seconds) < 2:
        return "too few"
    cuts = quantiles(seconds, n=20, method="inclusive")
    return f"half within {cuts[9]:5.1f} s, 95% within {cuts[18]:5.1f} s"


def main(patterns: list[str]) -> None:
    steps: dict[str, list[float]] = defaultdict(list)
    reasons: Counter[str] = Counter()
    read = wrote = 0
    for row in rows(patterns):
        steps[row["step"]].append(row["seconds"])
        read += row.get("gen_ai.usage.input_tokens", 0)
        wrote += row.get("gen_ai.usage.output_tokens", 0)
        if row["step"] == "ask" and not row.get("research.answered"):
            reasons[row.get("research.reason", "it broke")] += 1
    asked = len(steps["ask"])  # all of them. Also the ones that broke
    for step, seconds in steps.items():
        print(f"{step:6} {len(seconds):4} times, {half_and_most(seconds)}")
    print(f"{asked - reasons.total()} of {asked} answered. Without an answer:")
    for reason, count in reasons.most_common():
        print(f"  {count:3}  {reason}")
    each = (read * IN + wrote * OUT) / 1e6 / max(asked, 1)
    print(f"tokens for one question: {read // max(asked, 1)} in, {wrote // max(asked, 1)} out")
    print(f"in a cloud: {each * 1000:.2f} dollars for 1,000 questions")
    print(f"our server is cheaper from {SERVER / each:,.0f} questions a month")


if __name__ == "__main__":
    main(sys.argv[1:] or ["traces/*.jsonl"])
