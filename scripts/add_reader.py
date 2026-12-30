"""Give somebody a card.  uv run python -m scripts.add_reader 2047 --rooms rivers --librarian

It prints a new PIN once. The table only keeps its fingerprint, so nobody can look it up later.
"""

import argparse
import secrets

import psycopg
from argon2 import PasswordHasher

from research.settings import settings

parser = argparse.ArgumentParser()
parser.add_argument("card")
parser.add_argument("--rooms", nargs="*", default=[])
parser.add_argument("--librarian", action="store_true")
asked = parser.parse_args()
pin = f"{secrets.randbelow(10**8):08}"
with psycopg.connect(settings().database("owner")) as db:
    db.execute(
        "INSERT INTO readers VALUES (%s, %s, %s, %s) ON CONFLICT (card) DO UPDATE"
        " SET pin = EXCLUDED.pin, rooms = EXCLUDED.rooms, librarian = EXCLUDED.librarian",
        (asked.card, PasswordHasher().hash(pin), asked.rooms, asked.librarian),
    )
print(f"card {asked.card}, PIN {pin}, rooms {', '.join(asked.rooms) or 'none'}")
