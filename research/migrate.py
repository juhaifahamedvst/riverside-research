"""Bring the database up to date: run each numbered file in migrations/ once, in order.

uv run python -m research.migrate
"""

from pathlib import Path

import psycopg
from psycopg import sql

from research.settings import settings

FOLDER = Path("migrations")


def migrate(address: str) -> list[str]:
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
            if file.name in before:
                continue
            db.execute(file.read_text(encoding="utf-8"))
            db.execute("INSERT INTO migrations VALUES (%s)", (file.name,))
            done.append(file.name)
    return done  # all of it in one transaction: either everything or nothing


if __name__ == "__main__":
    names = migrate(settings().database("owner"))
    print("done:", ", ".join(names) or "nothing, it's up to date")
