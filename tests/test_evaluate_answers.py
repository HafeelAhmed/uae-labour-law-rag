"""Fact matching and answer metrics on small cases worked out by hand."""

import pytest

from uae_rag.evaluate_answers import Answer, has_fact, normalise, score_answers
from uae_rag.evaluation import Question, Source, rate

LAW = "law"


def make(identifier: str, facts: list[list[str]], articles: list[int]) -> Question:
    return Question(
        id=identifier,
        language="ar" if identifier.startswith("ar") else "en",
        question="?",
        answerable=bool(facts),
        sources=[Source(document_id=LAW, article_number=number) for number in articles],
        reference_answer="-",
        key_facts=facts,
        topic="t",
        split="test",
        pair_id=None,
        may_be_outdated=False,
    )


def test_wilson_interval() -> None:
    result = rate([True] * 8 + [False] * 2)
    assert (result.n, result.hits, result.rate) == (10, 8, 0.8)
    assert result.low == pytest.approx(0.4902, abs=1e-4)
    assert result.high == pytest.approx(0.9433, abs=1e-4)
    assert rate([]).rate is None
    assert rate([True]).high == 1.0
    assert rate([False]).low == 0.0


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("٥٠٬٠٠٠ درهم", "50000 درهم"),
        ("50,000 and 1,000,000.", "50000 and 1000000"),
        ("3, 14", "3 14"),
        ("أُسْـرة إلى", "اسره الي"),
        ("Can't pay 1.5%", "cant pay 1.5"),
        ("7pm", "7 pm"),
    ],
)
def test_normalise(text: str, expected: str) -> None:
    assert normalise(text) == expected


@pytest.mark.parametrize(
    ("text", "variants", "found"),
    [
        ("within ١٤ days", ["14"], True),
        ("Fourteen days", ["14", "fourteen"], True),
        ("140 days", ["14"], False),
        ("1.5 hours", ["5"], False),
        ("another day", ["no"], False),
        ("وبالأجر الأساسي", ["أساسي"], True),
        ("خلال ساعتين", ["ساعة"], False),
        ("50 ألف درهم", ["50,000"], False),
        ("not 14 days", ["14"], True),  # the known weakness
    ],
)
def test_has_fact(text: str, variants: list[str], found: bool) -> None:
    assert has_fact(text, variants) is found


def test_scores() -> None:
    questions = [
        make("en-01", [["14"], ["written"]], [1, 2]),
        make("en-02", [["30"]], [3]),
        make("en-03", [["60"]], [4]),
        make("en-04", [], []),
        make("ar-01", [["60", "ستون"]], [5]),
        make("ar-02", [], []),
    ]
    answers = {
        # all facts, two acceptable articles
        "en-01": Answer(refused=False, text="14 days, written", citations=[(LAW, 1), (LAW, 2)]),
        # right fact, but one of the two articles is wrong
        "en-02": Answer(refused=False, text="30 days", citations=[(LAW, 3), (LAW, 9)]),
        "en-03": Answer(refused=True, text="60", citations=[]),  # wrong refusal
        "en-04": Answer(refused=True, text="", citations=[]),  # right refusal
        "ar-01": Answer(refused=False, text="ستون يوما", citations=[]),  # right, nothing cited
        "ar-02": Answer(refused=False, text="نعم", citations=[(LAW, 1)]),  # should refuse
    }
    scores = score_answers(questions, answers)

    def counts(group: str) -> list[tuple[int, int]]:
        s = scores[group]
        rates = (s.answer_accuracy, s.citation_correctness, s.refusal_rate, s.wrong_refusals)
        return [(r.hits, r.n) for r in rates]

    assert counts("en") == [(2, 3), (1, 2), (1, 1), (1, 3)]
    assert counts("ar") == [(1, 1), (0, 1), (0, 1), (0, 1)]
    assert counts("all") == [(3, 4), (1, 3), (1, 2), (1, 4)]


def test_missing_answer_is_an_error() -> None:
    with pytest.raises(ValueError, match="exactly one answer"):
        score_answers([make("en-01", [["1"]], [1])], {})
