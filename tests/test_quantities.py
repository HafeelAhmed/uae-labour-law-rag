"""Numbers with their units, and whether a passage supports them."""

import pytest

from uae_rag.quantities import quantities, unsupported

PAY = "The employer shall pay to the worker, within (14) fourteen days from the end of it."
PAY_AR = "على صاحب العمل أن يؤدي للعامل خلال (14) أربعة عشر يوماً من تاريخ انتهاء العقد، أجوره."


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("(30) thirty days", {(30, "day")}),
        ("(90) ninety continuous or intermittent days", {(90, "day")}),
        ("(144) one hundred and forty four hours", {(144, "hour")}),
        ("(100,000) one hundred thousand UAE Dirham", {(100_000, "dirham")}),
        ("AED 50,000", {(50_000, "dirham")}),
        ("100 thousand dirhams", {(100_000, "dirham")}),
        ("ninety-nine days, eleven weeks", {(99, "day"), (11, "week")}),
        ("(25%) twenty-five percent of the wage", {(25, "percent")}),
        ("50% of the wage", {(50, "percent")}),
        ("one working day a week", {(1, "day"), (1, "week")}),
        ("one of the reasons", set()),
        ("50 or more workers", {(50, "")}),
        ("Clause (2) of this Article, Article 44", {(2, "article"), (44, "article")}),
        ("Clauses (4) and (6) of Article (9)", {(4, "article"), (6, "article"), (9, "article")}),
        ("Articles (58), (59) and (60)", {(58, "article"), (59, "article"), (60, "article")}),
        ("(15) خمسة عشر يوم عمل", {(15, "day")}),
        ("أحد عشر يوماً", {(11, "day")}),
        ("مائة يوم", {(100, "day")}),
        ("مئة يوم", {(100, "day")}),
        ("(144) مائة وأربعاً وأربعين ساعة", {(144, "hour")}),
        ("(200,000) مائتي ألف درهم", {(200_000, "dirham")}),
        ("(1,000,000) مليون درهم", {(1_000_000, "dirham")}),
        ("(18,000) ثمانية عشر ألف درهم", {(18_000, "dirham")}),
        ("(365) ثلاثمائة وخمس وستون يوماً", {(365, "day")}),
        ("(25) خمس وعشرين بالمائة من الأجر", {(25, "percent")}),
        ("٥٠٪ من الأجر", {(50, "percent")}),
        ("٥٠،٠٠٠ درهم", {(50_000, "dirham")}),
        ("شهرين وساعتين", {(2, "month"), (2, "hour")}),
        ("أسبوع واحد", {(1, "week")}),
        ("خلال شهر", {(1, "month")}),
        ("المادة رقم (54)", {(54, "article")}),
    ],
)
def test_quantities(text: str, expected: set[tuple[int, str]]) -> None:
    assert quantities(text) == expected


@pytest.mark.parametrize(
    "answer",
    [
        "Within 30 days.",
        "Within 53 days.",
        "Within 14 months.",
        "Within one day.",
        "Within a week.",
        "Within half a year.",
        "Within eleven days.",
        "Within thirteen days.",
        "Within sixteen days.",
        "Within ninety-nine days.",
        "Within one hundred days.",
        "Within a thousand days.",
    ],
)
def test_wrong_english_numbers(answer: str) -> None:
    assert unsupported(answer, [(53, PAY)])


@pytest.mark.parametrize(
    "answer",
    ["خلال ٣٠ يوماً", "خلال ٥٣ يوماً", "خلال مائة يوم", "خلال أحد عشر يوماً", "خلال ثلاثة عشر يوماً"]
    + ["خلال أسبوع واحد", "خلال شهر", "خلال 14 شهراً"],
)
def test_wrong_arabic_numbers(answer: str) -> None:
    assert unsupported(answer, [(53, PAY_AR)])


def test_right_numbers() -> None:
    assert not unsupported("Within 14 days. See Article 53.", [(53, PAY)])
    assert not unsupported("Within fourteen working days.", [(53, PAY)])
    assert not unsupported("خلال ١٤ يوماً حسب المادة 53.", [(53, PAY_AR)])


def test_labels_and_amendment_notes_are_not_support() -> None:
    text = "1. The notice is in writing.\n2. It is dated.\n* Amended by Decree-Law No. (9) of 2024."
    for answer in ("You need 2 days.", "You have 9 years.", "You pay 2024 dirhams."):
        assert unsupported(answer, [(9, text)])


def test_unit_in_the_passage_may_be_singular() -> None:
    text = "one working day without pay per week. Breaks of not less than an hour in total."
    assert not unsupported("You may take one day a week, and an hour of break.", [(1, text)])
