"""What may go in, and what may come out. Plain code, so nobody can talk it round."""

import hashlib
import hmac
import re
from decimal import Decimal

from research.clean import language, spell
from research.settings import settings

NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
THOUSANDS = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?")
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
    """Only letters and digits count: no capitals, no commas, no kind of quotation mark.

    A number is a word of its own. In Arabic, "by 152" is often written as one word.
    """
    return " ".join(re.findall(r"\d+|[^\W\d]+", spell(text).casefold().translate(ARABIC_DIGITS)))


def numbers(text: str) -> set[Decimal]:
    """30,000 is thirty thousand. 0,7 is the same as 0.7, as half of the world writes it."""
    found = NUMBER.findall(text.translate(ARABIC_DIGITS))
    whole = [n for n in found if THOUSANDS.fullmatch(n)]
    broken = [n for n in found if n not in whole and len(re.findall("[.,]", n)) < 2]
    return {Decimal(n.replace(",", "")) for n in whole} | {
        Decimal(n.replace(",", ".")) for n in broken
    }


def problem(question: str, answer: str, quotes: list[tuple[int, str]], given: list[str]) -> str:
    """Why this answer mustn't go out, or "" if it may. `given` are the texts the model read."""
    if not quotes:
        return "no quote"
    for source, words in quotes:
        if not 1 <= source <= len(given):
            return f"there's no source {source}"
        if len(plain(words).split()) < 3:
            return "a quote that's too short to prove anything"
        if plain(words) not in plain(given[source - 1]):
            return f"a quote that isn't in source {source}"
    known = numbers(question).union(*(numbers(words) for _, words in quotes))
    known |= {abs(a - b) for a in known for b in known}  # "1.6 degrees cooler" is fine, too
    if strange := numbers(answer) - known:
        return f"a number without a proof: {', '.join(map(str, sorted(strange)))}"
    if WEB.search(answer):
        return "an address in the answer"
    if (language(question) == "ar") != (language(answer) == "ar"):
        return "not in the reader's language"
    return ""
