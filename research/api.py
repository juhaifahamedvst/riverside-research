"""The door. It checks who's there, puts the work into the line, and gives out a ticket.

uv run uvicorn research.api:app --port 8086
"""

import hashlib
import re
import secrets
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Cookie, Depends, FastAPI, Form, HTTPException, Request, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from redis import Redis

from research import guard, tasks, uploads
from research.db import pool
from research.settings import settings

HOURS = 8  # so long, a login is good for
BIGGEST = 10_000_000  # bytes of a PDF
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; form-action 'self'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}
app = FastAPI(title="Riverside Research", docs_url=None, redoc_url=None, openapi_url=None)
hasher = PasswordHasher()
NOBODY = hasher.hash(secrets.token_urlsafe())  # so that a wrong card takes as long as a wrong PIN
redis: Redis = Redis.from_url(settings().redis_url, decode_responses=True)


@app.middleware("http")
async def safe_headers(
    request: Request, go_on: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await go_on(request)
    response.headers.update(HEADERS)
    return response


def too_often(name: str, most: int, seconds: int) -> bool:
    """Count in Redis, so that two doors count together."""
    with redis.pipeline() as both:
        both.incr(name)
        both.expire(name, seconds, nx=True)
        count, _ = both.execute()
    return int(count) > most


class Reader(BaseModel):
    card: str
    rooms: list[str]
    librarian: bool


def reader(pass_: Annotated[str | None, Cookie(alias="pass")] = None) -> Reader:
    """Who's asking? The rooms come fresh from the table, so a right that's gone is gone at once."""
    key = settings().secret.get_secret_value()
    try:
        card = jwt.decode(pass_ or "", key, algorithms=["HS256"])["sub"]
    except jwt.InvalidTokenError:
        raise HTTPException(401, "please log in") from None
    with pool("door").connection() as db:
        row = db.execute("SELECT * FROM readers WHERE card = %s", (card,)).fetchone()
    if row is None:
        raise HTTPException(401, "please log in")
    return Reader(card=row["card"], rooms=row["rooms"], librarian=row["librarian"])


Me = Annotated[Reader, Depends(reader)]


@app.post("/login")
def login(card: Annotated[str, Form()], pin: Annotated[str, Form()], response: Response) -> Reader:
    if too_often(f"login:{card[:20]}", 5, 900):
        raise HTTPException(429, "too many tries. Please wait a quarter of an hour")
    with pool("door").connection() as db:
        row = db.execute("SELECT * FROM readers WHERE card = %s", (card,)).fetchone()
    try:
        hasher.verify(row["pin"] if row else NOBODY, pin)
    except VerifyMismatchError:
        row = None
    if row is None:
        raise HTTPException(401, "card and PIN don't fit together")
    until = datetime.now(UTC) + timedelta(hours=HOURS)
    ticket = jwt.encode({"sub": card, "exp": until}, settings().secret.get_secret_value(), "HS256")
    response.set_cookie("pass", ticket, max_age=HOURS * 3600, httponly=True, samesite="strict",
                        secure=settings().secure_cookie)  # fmt: skip
    return Reader(card=card, rooms=row["rooms"], librarian=row["librarian"])


@app.post("/logout")
def logout(response: Response) -> None:
    response.delete_cookie("pass")


@app.get("/me")
def me(who: Me) -> Reader:
    return who


class Question(BaseModel):
    text: str = Field(min_length=5, max_length=500)


@app.post("/questions", status_code=202)
def put_question(question: Question, who: Me) -> dict[str, str]:
    if too_often(f"asked:{who.card}", settings().questions_per_hour, 3600):
        raise HTTPException(429, "that's enough for this hour. Please come back later")
    if int(redis.llen("people")) >= settings().room_in_line:
        raise HTTPException(503, "very busy right now. Please try again in ten minutes")
    ticket = secrets.token_urlsafe(16)
    with pool("door").connection() as db:
        db.execute(
            "INSERT INTO questions (ticket, reader, rooms, question) VALUES (%s, %s, %s, %s)",
            (ticket, guard.pseudonym(who.card), who.rooms, question.text),
        )
    tasks.answer_question.delay(ticket)
    return {"ticket": ticket}


@app.get("/questions/{ticket}")
def get_answer(ticket: str, who: Me) -> dict[str, Any]:
    """Only for the one who asked. For everybody else, this ticket doesn't exist."""
    with pool("door").connection() as db:
        row = db.execute(
            "SELECT state, answer, asked < now() - interval '10 minutes' AS old FROM questions"
            " WHERE ticket = %s AND reader = %s",
            (ticket, guard.pseudonym(who.card)),
        ).fetchone()
    if row is None:
        raise HTTPException(404, "no such ticket")
    if row["state"] == "waiting":
        return {"state": "lost" if row["old"] else "waiting", "before_you": redis.llen("people")}
    answer = row["answer"] or {}
    return {
        "state": row["state"],
        **{k: v for k, v in answer.items() if k not in ("reason", "raw")},
    }


@app.post("/papers", status_code=202)
def put_paper(file: UploadFile, room: Annotated[str, Form()], who: Me) -> dict[str, Any]:
    if room not in who.rooms:
        raise HTTPException(403, "that's not one of your reading rooms")
    if too_often(f"upload:{who.card}", 10, 3600):
        raise HTTPException(429, "ten files an hour are enough")
    content = file.file.read(BIGGEST + 1)
    if len(content) > BIGGEST or not content.startswith(b"%PDF-"):
        raise HTTPException(422, "only PDF files, and at most 10 MB")
    mark = hashlib.sha256(room.encode() + content).hexdigest()  # never the reader's file name
    uploads.FOLDER.mkdir(parents=True, exist_ok=True)
    (uploads.FOLDER / f"{mark}.pdf").write_bytes(content)
    title = re.sub(r"[^\w ()-]+|_", " ", Path(file.filename or "").stem)[:120].strip() or "A paper"
    with pool("door").connection() as db:
        row = db.execute(
            "INSERT INTO papers (number, title, language, room, fingerprint, state)"
            " VALUES (%s, %s, 'en', %s, %s, 'reading') ON CONFLICT (number) DO NOTHING"
            " RETURNING id",
            (f"upload:{mark}", title, room, mark),
        ).fetchone()
        if row is None:
            raise HTTPException(409, "this file is in this room already")
    tasks.read_upload.delay(row["id"])
    return {"paper": row["id"], "title": title}


@app.get("/papers/{paper}")
def get_paper(paper: int, who: Me) -> dict[str, Any]:
    with pool("door").connection() as db:
        row = db.execute(
            "SELECT title, state FROM papers WHERE id = %s AND room = ANY(%s)", (paper, who.rooms)
        ).fetchone()
    if row is None:
        raise HTTPException(404, "no such paper in your rooms")
    return dict(row)


@app.get("/health")
def health() -> dict[str, str]:
    """Can this door do its work? It asks both stores, and says which version it is."""
    redis.ping()
    with pool("door").connection() as db:
        db.execute("SELECT 1")
    return {"status": "ok", "version": settings().version}


app.mount("/", StaticFiles(directory="web", html=True))  # the page itself, for everybody
