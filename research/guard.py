"""What may go in, and what may come out. Plain code, so nobody can talk it round."""

import hashlib
import hmac
import re
from decimal import Decimal

from research.clean import language, spell
from research.settings import settings

NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
THOUSANDS = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?")
WORD = re.compile(r"\d+|[^\W\d]+")
TINY = {"a", "an", "the", "of", "and", "that", "و"}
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
    return " ".join(WORD.findall(spell(text).casefold().translate(ARABIC_DIGITS)))


def numbers(text: str) -> set[Decimal]:
    """30,000 is thirty thousand. 0,7 is the same as 0.7, as half of the world writes it."""
    found = NUMBER.findall(text.translate(ARABIC_DIGITS))
    whole = [n for n in found if THOUSANDS.fullmatch(n)]
    broken = [n for n in found if n not in whole and len(re.findall("[.,]", n)) < 2]
    return {Decimal(n.replace(",", "")) for n in whole} | {
        Decimal(n.replace(",", ".")) for n in broken
    }


def original(copied: str, text: str) -> str:
    """The paper's own words for this quote, or "" if they aren't there.

    A model that copies twenty words sometimes forgets a "the". So we look for the place, and show
    what stands in the paper, never the copy. Only tiny words may differ. All others must be there,
    in the same order: "four metres" and "nine metres" are also just one word apart.
    """
    places = [(plain(place[0]), place.start(), place.end()) for place in WORD.finditer(text)]
    solid = [number for number, (word, _, _) in enumerate(places) if word not in TINY]
    words = [places[number][0] for number in solid]
    wanted = [word for word in plain(copied).split() if word not in TINY]
    for start in range(len(words) - len(wanted) + 1 if wanted else 0):
        if words[start : start + len(wanted)] == wanted:
            first, last = solid[start], solid[start + len(wanted) - 1]
            if first and places[first - 1][0] in TINY:  # "The highest ...", not only "highest ..."
                first -= 1
            return text[places[first][1] : places[last][2]]
    return ""


def problem(question: str, answer: str, quotes: list[str]) -> str:
    """Why this answer mustn't go out, or "" if it may. `quotes` are the paper's own words."""
    if not quotes:
        return "no quote"
    if "" in quotes:
        return "a quote that isn't in the text"
    # Arabic glues "the", "and" and "by" to the next word, so there, two words are enough
    if any(len(plain(words).split()) < (2 if language(words) == "ar" else 3) for words in quotes):
        return "a quote that's too short to prove anything"
    known = numbers(question).union(*map(numbers, quotes))
    known |= {abs(a - b) for a in known for b in known}  # "1.6 degrees cooler" is fine, too
    if strange := numbers(answer) - known:
        return f"a number without a proof: {', '.join(map(str, sorted(strange)))}"
    if WEB.search(answer):
        return "an address in the answer"
    if (language(question) == "ar") != (language(answer) == "ar"):
        return "not in the reader's language"
    return ""
