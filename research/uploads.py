"""A PDF from a reader: read it page by page, cut it, embed it at once, and it can be found."""

from pathlib import Path

from pgvector import HalfVector
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from research.clean import language, wash
from research.db import pool
from research.embed import embedder
from research.load import cut

FOLDER = Path("data") / "uploads"
PAGES = 100  # more than that is a book, and it would keep everybody else waiting


def read_pages(file: Path) -> list[str]:
    """The text of each page. A scanned page is only a picture, so it comes out empty."""
    return [wash(page.extract_text()) for page in PdfReader(file).pages[:PAGES]]


def finish(paper: int, state: str, spoken: str = "en") -> None:
    with pool("night").connection() as db:
        db.execute("UPDATE papers SET state = %s, language = %s WHERE id = %s",
                   (state, spoken, paper))  # fmt: skip


def work_on(paper: int) -> None:
    with pool("night").connection() as db:
        row = db.execute(
            "SELECT number, title, room FROM papers WHERE id = %s AND state = 'reading'", (paper,)
        ).fetchone()
    if row is None:  # a second delivery. It's done already
        return
    file = FOLDER / f"{row['number'].removeprefix('upload:')}.pdf"
    try:
        pages = read_pages(file)
    except (PyPdfError, OSError, ValueError) as error:
        return finish(paper, f"can't be read: {type(error).__name__}")
    whole = " ".join(pages)
    if len(whole) < 200:
        return finish(paper, "has no text, only pictures")
    spoken = "ar" if language(whole) == "ar" else "en"
    bodies = [
        (number, body)
        for number, text in enumerate(pages, start=1)
        if text
        for body in cut(row["title"], text, embedder().length)
    ]
    vectors = [embedder().passages([body])[0] for _, body in bodies]
    with pool("night").connection() as db, db.transaction(), db.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO pieces (paper, part, page, room, language, body, embedding)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (paper, part) DO NOTHING",
            [
                (paper, part, page, row["room"], spoken, body, HalfVector(vector))
                for part, ((page, body), vector) in enumerate(zip(bodies, vectors, strict=True))
            ],
        )
    finish(paper, "ready", spoken)
