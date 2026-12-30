from research.clean import clean, language, spell, wash
from research.load import cut

LONG = "The river rose in the night and the people of the town went up to the old church. " * 4


def paper(title="A title", summary=LONG):
    return clean("oai:doaj.org/article:7", title, summary, [], "J", "2020-05", "", "", "places")


def test_wash_takes_out_everything_that_is_not_text():
    word = "<!--[if gte mso 9]> Normal 0 false <![endif]-->"
    assert wash(f"{word}<p>Caf\u00c3\u00a9 &amp;amp; tea</p>\u200b\r\n now") == "Café & tea now"


def test_a_smaller_sign_is_not_a_tag():
    assert wash("differences (p<0.05) and a > b") == "differences (p<0.05) and a > b"


def test_the_language_comes_from_the_text():
    assert language(LONG) == "en"
    assert language("ارتفع النهر في الليل وذهب أهل المدينة إلى التل القديم") == "ar"
    assert language("El río subió de noche y la gente del pueblo fue a la iglesia") == "other"
    assert language("پنجاب گندم کی پیداوار چاول") == "other"


def test_arabic_gets_one_spelling():
    assert spell("تک\u0640اليف") == spell("تكاليف") == "تكاليف"


def test_a_summary_that_says_nothing_is_left_out():
    assert paper(summary="No summary.") is None
    assert (paper() or {})["year"] == 2020


def test_long_texts_are_cut_between_sentences_and_nothing_is_lost():
    pieces = cut("Title", LONG, lambda text: len(text.split()), room=30)
    assert all(len(piece.split()) <= 30 for piece in pieces)
    assert " ".join(piece.split("\n", 1)[1] for piece in pieces) == LONG.strip()
