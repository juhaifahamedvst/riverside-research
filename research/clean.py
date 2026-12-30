"""Wash each paper before it comes in. What isn't clean here is wrong everywhere afterwards."""

import html
import re
import unicodedata
from typing import TypedDict

SHORTEST = 200  # characters. A shorter "summary" is usually only the title once more
COMMENTS = re.compile(r"<!--.*?-->", re.DOTALL)  # Word hides its settings in them
TAGS = re.compile(r"</?[a-zA-Z][^<>]*>")
BROKEN = re.compile(r"(?:[ÂÃ]|â€)[^\x00-\x7f]")  # "é" that was read in the wrong alphabet
ARABIC = re.compile(r"[\u0600-\u06ff]")
LATIN = re.compile(r"[a-zA-Z]")
# Many Arabic journals type the Persian kaf and yeh. They look the same, but no search finds them.
# Vowel signs and the stretching line (tatweel) also differ from journal to journal.
SPELLING = str.maketrans({"ک": "ك", "ی": "ي", "ـ": None} | dict.fromkeys(range(0x64B, 0x653)))
# Small words that nearly every English text has. Spanish or Indonesian ones don't have them.
ENGLISH = re.compile(r"\b(the|of|and|was|were|with|that|this|from|is|are)\b", re.IGNORECASE)


class Paper(TypedDict):
    number: str
    title: str
    summary: str
    authors: list[str]
    journal: str
    year: int
    doi: str
    link: str
    subject: str
    language: str


def mend(broken: re.Match[str]) -> str:
    try:
        return broken[0].encode("cp1252").decode("utf-8")
    except UnicodeError:  # it only looked broken
        return broken[0]


def wash(text: str) -> str:
    """No tags, no &amp;, no invisible signs, no double spaces. Letters in one spelling."""
    text = TAGS.sub(" ", COMMENTS.sub(" ", html.unescape(html.unescape(text))))
    text = BROKEN.sub(mend, text)
    text = unicodedata.normalize("NFC", text)
    text = "".join(c for c in text if unicodedata.category(c) not in ("Cf", "Cc") or c in "\n\t")
    return " ".join(text.split())


def spell(text: str) -> str:
    """One spelling for Arabic. The papers go through here, and later each question, too."""
    return text.translate(SPELLING)


def language(text: str) -> str:
    """The journal's language isn't the summary's. So we look at the text itself."""
    arabic, latin = len(ARABIC.findall(text)), len(LATIN.findall(text))
    if arabic > latin:
        # Persian and Urdu use the same script. These four letters don't exist in Arabic.
        return "other" if len(re.findall("[پچژگ]", text)) > arabic / 200 else "ar"
    words = len(text.split())
    return "en" if words and len(ENGLISH.findall(text)) / words > 0.12 else "other"


def clean(
    number: str,
    title: str,
    summary: str,
    authors: list[str],
    journal: str,
    published: str,
    doi: str,
    link: str,
    subject: str,
) -> Paper | None:
    title, summary = wash(title), wash(summary)
    spoken = language(summary)
    if spoken == "ar":
        title, summary = spell(title), spell(summary)
    if len(summary) < SHORTEST or not title or spoken == "other":
        return None
    return Paper(
        number=number.removeprefix("oai:doaj.org/article:"),
        title=title,
        summary=summary,
        authors=[wash(name) for name in authors if name][:20],
        journal=wash(journal),
        year=int(published[:4]) if published[:4].isdigit() else 0,
        doi=doi.strip(),
        link=link if link.startswith(("https://", "http://")) else "",
        subject=subject,
        language=spoken,
    )
