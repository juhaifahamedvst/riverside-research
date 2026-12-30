"""What may go in, and what may come out. Plain code, so nobody can talk it round."""

import hashlib
import hmac
import re

from research.clean import language, spell
from research.settings import settings

NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
WEB = re.compile(r"https?:|www\.|[\w.+-]+@[\w-]+\.\w", re.IGNORECASE)
PRIVATE = [  # what readers sometimes type into a search box, and what no log should keep
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "<email>"),
    (re.compile(r"(?i)\b(?:card|member)\s*(?:number|no\.?|nr\.?)?\s*:?\s*\d{4}\b"), "<card>"),
    (re.compile(r"\+?\d[\d ()-]{7,}\d"), "<phone>"),
]
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789.")


def pseudonym(card: str) -> str:
    """2047 becomes R-…: always the same, but nobody can turn it back without the secret."""
    key = settings().secret.get_secret_value().encode()
    return "R-" + hmac.new(key, card.encode(), hashlib.sha256).hexdigest()[:8]


def without_private(text: str) -> str:
    for pattern, label in PRIVATE:
        text = pattern.sub(label, text)
    return text


def plain(text: str) -> str:
    """Only the letters and digits count: no capitals, no commas, no kind of quotation mark."""
    return " ".join(re.findall(r"\w+", spell(text).casefold().translate(ARABIC_DIGITS)))


def numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in NUMBER.findall(text.translate(ARABIC_DIGITS))}


def problem(question: str, answer: str, quotes: list[tuple[int, str]], given: list[str]) -> str:
    """Why this answer mustn't go out, or "" if it may. `given` are the texts the model read."""
    if not quotes:
        return "no quote"
    for source, words in quotes:
        if not 1 <= source <= len(given):
            return f"there's no source {source}"
        if len(plain(words).split()) < 4:
            return "a quote that's too short to prove anything"
        if plain(words) not in plain(given[source - 1]):
            return f"a quote that isn't in source {source}"
    known = numbers(question).union(*(numbers(words) for _, words in quotes))
    if strange := numbers(answer) - known:
        return f"a number without a proof: {', '.join(sorted(strange))}"
    if WEB.search(answer):
        return "an address in the answer"
    if (language(question) == "ar") != (language(answer) == "ar"):
        return "not in the reader's language"
    return ""
