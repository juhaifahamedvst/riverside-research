"""Fetch papers from DOAJ, the Directory of Open Access Journals.

uv run python -m research.doaj fetch agriculture 20000    one subject, at most so many papers
uv run python -m research.doaj arabic                     the Arabic papers of these subjects
uv run python -m research.doaj count

DOAJ gives away the title and the summary of each paper for free (CC0). The door for that is
called OAI-PMH: ask for a list, get 300 papers and a token, come back with the token for more.
"""

import json
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
from defusedxml.ElementTree import fromstring  # a stranger's XML: no tricks, please

from research.clean import Paper, clean

DOOR = "https://doaj.org/oai.article"
SEARCH = "https://doaj.org/api/search/articles/"  # at most 1,000 papers for one question
FOLDER = Path("data")
SUBJECTS = {  # what Riverside's readers ask for, and DOAJ's own name of each shelf
    "agriculture": "LCC:Agriculture (General)",
    "environment": "LCC:Environmental sciences",
    "libraries": "LCC:Bibliography. Library science. Information resources",
    "cities": "LCC:Urban groups. The city. Urban sociology",
    "places": "LCC:Geography (General)",
}
OAI = "{http://www.openarchives.org/OAI/2.0/}"
DOAJ = "{http://doaj.org/features/oai_doaj/1.0/}"


def ask(web: httpx.Client, **question: str) -> ET.Element:
    """One polite question. DOAJ allows two a second. If it says "later", we wait."""
    for attempt in range(6):
        try:
            answer = web.get(DOOR, params=question)
        except httpx.TransportError:
            answer = None
        if answer is not None and answer.is_success:
            return fromstring(answer.content)
        later = answer.headers.get("Retry-After", "") if answer is not None else ""
        time.sleep(int(later) if later.isdigit() else 2**attempt)
    raise RuntimeError("DOAJ doesn't answer. Try again tomorrow, it carries on where it stopped")


def read(page: ET.Element, subject: str) -> Iterator[Paper | None]:
    """Each record becomes a Paper, or None if a reader couldn't use it."""
    for record in page.iter(f"{OAI}record"):
        fields = record.find(f".//{DOAJ}doajArticle")
        if fields is None:  # DOAJ has taken it back, so only its number comes
            yield None
            continue

        def text(name: str, fields: ET.Element = fields) -> str:
            return fields.findtext(f".//{DOAJ}{name}") or ""

        yield clean(
            number=record.findtext(f".//{OAI}identifier") or "",
            title=text("title"),
            summary=text("abstract"),
            authors=[name.text or "" for name in fields.iter(f"{DOAJ}name")],
            journal=text("journalTitle"),
            published=text("publicationDate"),
            doi=text("doi"),
            link=text("fullTextUrl"),
            subject=subject,
        )


def fetch(subject: str, wanted: int) -> None:
    """Page by page into a file. The token is kept, so we can stop at any moment."""
    papers, mark = FOLDER / f"{subject}.jsonl", FOLDER / f"{subject}.token"
    have = sum(1 for _ in papers.open(encoding="utf-8")) if papers.exists() else 0
    with httpx.Client(timeout=90, headers={"User-Agent": "riverside-research/1.0"}) as web:
        if mark.exists():
            question = {"resumptionToken": mark.read_text()}
        else:
            shelves = ask(web, verb="ListSets").iter(f"{OAI}set")
            shelf = {s.findtext(f"{OAI}setName"): s.findtext(f"{OAI}setSpec") for s in shelves}
            question = {"metadataPrefix": "oai_doaj", "set": shelf[SUBJECTS[subject]] or ""}
        seen = 0
        while have < wanted:
            page = ask(web, verb="ListRecords", **question)
            found = list(read(page, subject))
            good = [paper for paper in found if paper]
            with papers.open("a", encoding="utf-8") as file:
                file.writelines(json.dumps(paper, ensure_ascii=False) + "\n" for paper in good)
            seen, have = seen + len(found), have + len(good)
            print(f"{subject}: {seen} seen, {have} kept", flush=True)
            token = page.findtext(f".//{OAI}resumptionToken")
            if not token:  # that was the last page
                break
            mark.write_text(token)
            question = {"resumptionToken": token}
            time.sleep(1)


def arabic() -> None:
    """The first door can't sort by language: of 300 papers, one or two are in Arabic.

    The second door is a search. We look for the word "in" (في), year by year, because one
    question gives at most 1,000 papers.
    """
    papers = FOLDER / "arabic.jsonl"
    papers.unlink(missing_ok=True)
    have = 0
    with httpx.Client(timeout=90, headers={"User-Agent": "riverside-research/1.0"}) as web:
        for subject, shelf in SUBJECTS.items():
            for year in range(2010, 2027):
                asked = f'bibjson.abstract:في AND bibjson.year.exact:"{year}"'
                asked += f' AND bibjson.subject.term.exact:"{shelf.removeprefix("LCC:")}"'
                for page in range(1, 11):
                    answer = web.get(SEARCH + quote(asked), params={"pageSize": 100, "page": page})
                    found = answer.raise_for_status().json()["results"]
                    good = [paper for one in found if (paper := read_search(one, subject))]
                    with papers.open("a", encoding="utf-8") as file:
                        rows = (json.dumps(paper, ensure_ascii=False) + "\n" for paper in good)
                        file.writelines(rows)
                    have += len(good)
                    time.sleep(0.5)
                    if len(found) < 100:
                        break
            print(f"arabic, {subject}: {have} kept", flush=True)


def read_search(one: dict[str, Any], subject: str) -> Paper | None:
    about = one["bibjson"]
    paper = clean(
        number=one["id"],
        title=about.get("title", ""),
        summary=about.get("abstract", ""),
        authors=[author.get("name", "") for author in about.get("author", [])],
        journal=about.get("journal", {}).get("title", ""),
        published=str(about.get("year", "")),
        doi=next((i.get("id", "") for i in about["identifier"] if i["type"] == "doi"), ""),
        link=next((link.get("url", "") for link in about.get("link", [])), ""),
        subject=subject,
    )
    return paper if paper and paper["language"] == "ar" else None


def count() -> None:
    languages: Counter[str] = Counter()
    numbers: Counter[str] = Counter()
    for file in FOLDER.glob("*.jsonl"):
        for line in file.open(encoding="utf-8"):
            paper = json.loads(line)
            languages[paper["language"]] += 1
            numbers[paper["number"]] += 1
    print(f"{len(numbers)} papers, {dict(languages)}, {numbers.total() - len(numbers)} twice")


if __name__ == "__main__":
    FOLDER.mkdir(exist_ok=True)
    if sys.argv[1] == "fetch":
        fetch(sys.argv[2], int(sys.argv[3]))
    elif sys.argv[1] == "arabic":
        arabic()
    else:
        count()
