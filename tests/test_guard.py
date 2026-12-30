from decimal import Decimal as D

import pytest

from research.guard import numbers, plain, problem, pseudonym, without_private

TEXTS = [
    "City forest\nInside the forest it was 30.2 degrees, and around it 31.8 degrees at noon.",
    "أمطار\nزادت كمية الأمطار في المدينة بنسبة 12 في المئة خلال عشر سنوات",
]
ASKED = "How warm is it in the forest?"
QUOTE = (1, "Inside the forest it was 30.2 degrees")


def test_a_good_answer_may_go_out():
    assert problem(ASKED, "It was 30.2 degrees in the forest.", [QUOTE], TEXTS) == ""


def test_capitals_and_commas_in_a_quote_do_not_matter():
    quote = (1, "“inside the forest, it was 30.2 Degrees…”")
    assert problem(ASKED, "It was 30.2 degrees.", [quote], TEXTS) == ""


@pytest.mark.parametrize(
    ("answer", "quotes", "why"),
    [
        ("It was warm in the forest.", [], "no quote"),
        ("It was warm in there.", [(3, "Inside the forest it was")], "there's no source 3"),
        ("It was warm in there.", [(1, "the forest")], "a quote that's too short"),
        ("It was cold in there.", [(1, "it was freezing cold in there")], "isn't in source 1"),
        ("It was 25 degrees in there.", [QUOTE], "a number without a proof: 25"),
        ("It was 30.2. See www.trees.test for the rest.", [QUOTE], "an address"),
        ("كانت الحرارة 30.2 درجة في الغابة", [QUOTE], "not in the reader's language"),
    ],
)
def test_these_stay_inside(answer, quotes, why):
    assert why in problem(ASKED, answer, quotes, TEXTS)


def test_a_number_may_be_glued_to_a_word():
    assert plain("زادت بـ152 كجم") == plain("زادت ب 152 كجم")


def test_a_difference_between_two_quoted_numbers_is_proved():
    both = [QUOTE, (1, "and around it 31.8 degrees")]
    assert problem(ASKED, "It was 1.6 degrees cooler in the forest.", both, TEXTS) == ""
    assert "1.7" in problem(ASKED, "It was 1.7 degrees cooler in the forest.", both, TEXTS)


def test_numbers_from_all_over_the_world():
    assert numbers("30,000 tons, 0,7 degrees, ٣٫٥ and 12.50") == {
        30000,
        D("0.7"),
        D("3.5"),
        D("12.5"),
    }


def test_arabic_digits_count_as_numbers():
    quote = (2, "زادت كمية الأمطار في المدينة بنسبة 12 في المئة")
    assert problem("كم زادت الأمطار؟", "زادت الأمطار بنسبة ١٢ في المئة", [quote], TEXTS) == ""


def test_private_things_do_not_reach_the_log():
    text = "I'm on card number 2047, call +1 555 0100 22 or write to tan@post.example please"
    assert without_private(text) == "I'm on <card>, call <phone> or write to <email> please"


def test_a_pseudonym_is_always_the_same_and_never_the_card():
    assert pseudonym("2047") == pseudonym("2047") != pseudonym("1138")
    assert "2047" not in pseudonym("2047")
