"""A small library for the exam in the pipeline: 1,000 papers. Among them are all the right ones."""

import gzip
import json
from pathlib import Path

import psycopg

from research.load import count_words, load
from research.settings import settings
from research.tasks import embed_some

FILE = Path(__file__).with_name("library.jsonl.gz")

if __name__ == "__main__":
    papers = [json.loads(line) for line in gzip.open(FILE, "rt", encoding="utf-8")]
    with psycopg.connect(settings().database("night"), autocommit=True) as db:
        print(load(db, papers))
        count_words(db)
    pieces = 0
    while done := embed_some():
        pieces += done
    print(pieces, "pieces are ready")
