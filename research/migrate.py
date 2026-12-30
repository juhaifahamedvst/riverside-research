"""Bring the database up to date: run each numbered file in migrations/ once, in order.

uv run python -m research.migrate          all of them
uv run python -m research.migrate 2        only up to number 2 (before the first big load)
"""

import sys
from pathlib import Path

import psycopg
from psycopg import sql

from research.settings import settings

FOLDER = Path("migrations")


def migrate(address: str, last: int = 999) -> list[str]:
    done = []
    with psycopg.connect(address) as db:
        db.execute("SELECT pg_advisory_xact_lock(86)")  # two servers starting at once: one waits
        for role in ("door", "helper", "night"):
            if not db.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone():
                db.execute(sql.SQL("CREATE ROLE {} LOGIN").format(sql.Identifier(role)))
            password = getattr(settings(), f"{role}_password").get_secret_value()
            db.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(sql.Identifier(role), password))
        db.execute("CREATE TABLE IF NOT EXISTS migrations (name text PRIMARY KEY)")
        before = {name for (name,) in db.execute("SELECT name FROM migrations")}
        for file in sorted(FOLDER.glob("*.sql")):
            if file.name in before or int(file.name[:3]) > last:
                continue
            db.execute(file.read_text(encoding="utf-8"))
            db.execute("INSERT INTO migrations VALUES (%s)", (file.name,))
            done.append(file.name)
    return done  # all of it in one transaction: either everything or nothing


if __name__ == "__main__":
    names = migrate(settings().database("owner"), int(sys.argv[1]) if sys.argv[1:] else 999)
    print("done:", ", ".join(names) or "nothing, it's up to date")
