"""The work behind the door, with Celery. Two lines: one for people, one for the night.

uv run celery -A research.tasks worker -Q people --pool solo -n people@%h
uv run celery -A research.tasks worker -Q night --pool solo -n night1@%h
uv run celery -A research.tasks call research.tasks.plan_night
"""

from math import ceil
from typing import Any

from celery import Celery
from celery.signals import worker_init, worker_ready
from celery.utils.log import get_task_logger
from pgvector import HalfVector

from research import answer, uploads
from research.db import pool
from research.embed import NAME, embedder
from research.load import count_words
from research.settings import settings

BATCH = 32  # pieces at a time: about four seconds of work. That's all a crash can cost

app = Celery("research", broker=settings().redis_url)
app.conf.update(
    task_ignore_result=True,  # results go into PostgreSQL, where the door can find them
    task_acks_late=True,  # a job only leaves the line when it's done
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,  # don't take a second job while the first is on the desk
    broker_transport_options={"visibility_timeout": 600},  # after that, somebody else gets it
    task_time_limit=300,
    broker_connection_retry_on_startup=True,
    task_routes={
        "research.tasks.answer_question": {"queue": "people"},
        "research.tasks.read_upload": {"queue": "people"},
        "research.tasks.plan_night": {"queue": "people"},
        "research.tasks.tidy_up": {"queue": "people"},
        "research.tasks.night_shift": {"queue": "night"},
    },
    beat_schedule={
        "anything left to do?": {"task": "research.tasks.plan_night", "schedule": 300.0},
        "throw away old questions": {"task": "research.tasks.tidy_up", "schedule": 3600.0},
    },
)
log = get_task_logger(__name__)

TAKE = """SELECT id, body FROM pieces WHERE embedding IS NULL
ORDER BY id LIMIT %s FOR UPDATE SKIP LOCKED"""


@worker_init.connect
def warm_up(**_: object) -> None:
    """Load the model before the first job, and check that it fits the vectors in the table."""
    embedder().question("warm up")
    with pool("night").connection() as db:
        db.execute(
            "INSERT INTO facts VALUES ('embedding model', %s) ON CONFLICT DO NOTHING", (NAME,)
        )
        row = db.execute("SELECT value FROM facts WHERE name = 'embedding model'").fetchone()
    if row and row["value"] != NAME:
        raise SystemExit(f"the vectors come from {row['value']}, but this program has {NAME}")


@worker_ready.connect
def nobody_is_forgotten(sender: Any, **_: object) -> None:
    """After a power cut, the questions still wait, but their worker is gone, and nobody knows it.

    So a new worker for people asks the table: who hasn't got an answer yet? If a job comes twice
    because of that, it does no harm: the second one sees that it's done.
    """
    if sender.hostname.startswith("people"):
        log.info("%s were waiting", again())


def again() -> int:
    with pool("helper").connection() as db:
        questions = db.execute("SELECT ticket FROM questions WHERE state = 'waiting'").fetchall()
    with pool("night").connection() as db:
        papers = db.execute("SELECT id FROM papers WHERE state = 'reading'").fetchall()
    for row in questions:
        answer_question.delay(row["ticket"])
    for row in papers:
        read_upload.delay(row["id"])
    return len(questions) + len(papers)


def embed_some(most: int = BATCH) -> int:
    """Take pieces without a vector, and give them one. The table itself is the to-do list.

    SKIP LOCKED: two workers never take the same piece. If one dies, its pieces are simply free
    again, because nothing was written yet.
    """
    with pool("night").connection() as db, db.transaction():
        rows = db.execute(TAKE, (most,)).fetchall()
        if rows:
            vectors = embedder().passages([row["body"] for row in rows])
            with db.cursor() as cursor:
                cursor.executemany(
                    "UPDATE pieces SET embedding = %s WHERE id = %s",
                    [(HalfVector(v), row["id"]) for v, row in zip(vectors, rows, strict=True)],
                )
    return len(rows)


@app.task
def night_shift() -> None:
    """A job is only a permission: "take the next 32". So a job too many does no harm."""
    log.info("%s pieces", embed_some())


@app.task
def plan_night() -> None:
    """How many batches are left, and how many jobs are in the line? Add what's missing."""
    with pool("night").connection() as db:
        row = db.execute("SELECT count(*) AS left FROM pieces WHERE embedding IS NULL").fetchone()
    with app.connection_for_read() as line:
        waiting = line.default_channel.client.llen("night")
    missing = ceil((row["left"] if row else 0) / BATCH) - waiting
    for _ in range(missing):
        night_shift.delay()
    log.info("%s jobs for the night shift", max(missing, 0))


@app.task(soft_time_limit=240)
def answer_question(ticket: str) -> None:
    answer.work_on(ticket)


@app.task(soft_time_limit=240)
def read_upload(paper: int) -> None:
    uploads.work_on(paper)


@app.task
def tidy_up() -> None:
    with pool("helper").connection() as db:
        gone = db.execute(
            "DELETE FROM questions WHERE asked < now() - make_interval(days => %s)",
            (settings().keep_days,),
        ).rowcount
    with pool("night").connection() as db:
        count_words(db)
    log.info("%s old questions deleted, and all words counted again", gone)
