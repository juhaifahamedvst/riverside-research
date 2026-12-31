"""A database of its own for the tests, and a pretend embedding model that needs no download."""

import os
import zlib
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import psycopg
import pytest
from numpy.typing import NDArray

os.environ["DB_NAME"] = "research_test"  # before anything reads the settings
os.environ["REDIS_URL"] = os.environ.get("TEST_REDIS_URL", "redis://127.0.0.1:6386/15")
os.environ["SECRET"] = "only-for-tests-only-for-tests-only-for-tests"
os.environ["SECURE_COOKIE"] = "false"

from research import answer, load, search, tasks, uploads, watch
from research.migrate import migrate
from research.settings import settings


class PretendEmbedder:
    """Texts with the same words get similar vectors. That's enough to test the plumbing."""

    def length(self, text: str) -> int:
        return len(text.split())

    def question(self, text: str) -> NDArray[np.float32]:
        return self.passages([text])[0]

    def passages(self, texts: list[str]) -> NDArray[np.float32]:
        result = np.full((len(texts), 384), 0.001, np.float32)
        for row, text in zip(result, texts, strict=True):
            for word in text.casefold().split():
                row[zlib.crc32(word.strip(".,?").encode()) % 384] += 1
        return result / np.linalg.norm(result, axis=1, keepdims=True)


@pytest.fixture(autouse=True)
def pretend_model(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(watch, "FILE", tmp_path / "traces" / "test.jsonl")
    for module in (answer, load, search, tasks, uploads):
        monkeypatch.setattr(module, "embedder", lambda: PretendEmbedder())


def empty_database(name: str) -> str:
    owner = settings().database("owner")
    with psycopg.connect(owner.replace("research_test", "postgres"), autocommit=True) as db:
        db.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
        db.execute(f"CREATE DATABASE {name}")
    return owner.replace("research_test", name)


@pytest.fixture(scope="session")
def fresh_database() -> str:
    owner = empty_database("research_test")
    migrate(owner)
    return owner


@pytest.fixture
def stores(fresh_database: str) -> Iterator[psycopg.Connection]:
    from research.api import redis

    redis.flushdb()  # number 15, not the real one
    with psycopg.connect(fresh_database, autocommit=True) as db:
        db.execute("TRUNCATE papers, readers, questions, facts CASCADE")
        yield db


def put(
    db: psycopg.Connection, title: str, text: str, room: str | None = None, language: str = "en"
) -> int:
    """One paper with one piece and its vector."""
    row = db.execute(
        "INSERT INTO papers (number, title, language, room, fingerprint)"
        " VALUES (%s, %s, %s, %s, '') RETURNING id",
        (title, title, language, room),
    ).fetchone()
    assert row
    vector = PretendEmbedder().question(f"{title} {text}").tolist()
    db.execute(
        "INSERT INTO pieces (paper, part, room, language, body, embedding)"
        " VALUES (%s, 1, %s, %s, %s, %s::real[]::halfvec)",
        (row[0], room, language, f"{title}\n{text}", vector),
    )
    return int(row[0])
