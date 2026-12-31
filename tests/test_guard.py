from decimal import Decimal as D

import pytest

from research.guard import (
    numbers,
    original,
    plain,
    problem,
    pseudonym,
    without_private,
)

TEXT = (
    "City forest\nInside the forest, it was 30.2 degrees, and around it 31.8 degrees at noon."
    " The small trees at the edge of the forest didn't cool the air, and that's not a surprise."
)
ASKED = "How warm is it in the forest?"
QUOTE = "Inside the forest, it was 30.2 degrees"


def test_a_good_answer_may_go_out():
    assert problem(ASKED, "It was 30.2 degrees in the forest.", [original(QUOTE, TEXT)]) == ""


@pytest.mark.parametrize(
    "copied",
    [
        "“inside the forest it was 30.2 Degrees…”",  # capitals, commas, quotation marks
        "Inside forest, it was 30.2 degrees, and around it",  # forgot a "the"
        "Inside the the forest, it was 30.2 degrees",  # wrote one twice
    ],
)
def test_the_reader_sees_the_papers_own_words(copied):
    assert original(copied, TEXT).startswith("Inside the forest, it was 30.2 degrees")


@pytest.mark.parametrize(
    "copied",
    [
        "Inside the forest, it was freezing cold at midnight",
        "Inside the forest, it was 30.3 degrees, and around it 31.8 degrees at noon",
        "the edge of the forest didn't cool the air, and that's a surprise",  # the "not" is gone
        "Outside the forest, it was 30.2 degrees",  # one other word is enough
    ],
)
def test_other_words_are_not_a_quote(copied):
    assert original(copied, TEXT) == ""


@pytest.mark.parametrize(
    ("answer", "quotes", "why"),
    [
        ("It was warm in the forest.", [], "no quote"),
        ("It was warm in there.", [""], "a quote that isn't in the text"),
        ("It was warm in there.", ["the forest"], "a quote that's too short"),
        ("It was 25 degrees in there.", [QUOTE], "a number without a proof: 25"),
        ("It was 30.2. See www.trees.test for the rest.", [QUOTE], "an address"),
        ("كانت الحرارة 30.2 درجة في الغابة", [QUOTE], "not in the reader's language"),
    ],
)
def test_these_stay_inside(answer, quotes, why):
    assert why in problem(ASKED, answer, quotes)


def test_a_number_may_be_glued_to_a_word():
    assert plain("زادت بـ152 كجم") == plain("زادت ب 152 كجم")


def test_a_difference_between_two_quoted_numbers_is_proved():
    both = [QUOTE, "and around it 31.8 degrees"]
    assert problem(ASKED, "It was 1.6 degrees cooler in the forest.", both) == ""
    assert "1.7" in problem(ASKED, "It was 1.7 degrees cooler in the forest.", both)


def test_numbers_from_all_over_the_world():
    assert numbers("30,000 tons, 0,7 degrees, ٣٫٥ and 12.50") == {
        30000,
        D("0.7"),
        D("3.5"),
        D("12.5"),
    }


def test_two_arabic_words_say_as_much_as_three_english_ones():
    answer = "The centre of the city has the highest risk."
    assert problem("Where is the highest risk?", answer, ["وسط المدينة"]) == ""
    assert "too short" in problem("Where is the highest risk?", answer, ["the centre"])


def test_arabic_digits_count_as_numbers():
    quote = "زادت كمية الأمطار في المدينة بنسبة 12 في المئة"
    assert problem("كم زادت الأمطار؟", "زادت الأمطار بنسبة ١٢ في المئة", [quote]) == ""


def test_private_things_do_not_reach_the_log():
    text = "I'm on card number 2047, call +1 555 0100 22 or write to tan@post.example please"
    assert without_private(text) == "I'm on <card>, call <phone> or write to <email> please"


def test_a_pseudonym_is_always_the_same_and_never_the_card():
    assert pseudonym("2047") == pseudonym("2047") != pseudonym("1138")
    assert "2047" not in pseudonym("2047")
