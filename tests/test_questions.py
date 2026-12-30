"""Checks questions.jsonl itself. Run this after editing the questions."""

import re
from collections import Counter, defaultdict

import pytest
from pydantic import ValidationError

from uae_rag.evaluate_answers import has_fact, normalise
from uae_rag.evaluation import Question, load_questions
from uae_rag.models import load_sources

QUESTIONS = load_questions()


def test_counts_and_split_are_balanced() -> None:
    counts = Counter((q.language, q.answerable, q.split) for q in QUESTIONS)
    for language in ("ar", "en"):
        assert counts[language, True, "tuning"] == 12
        assert counts[language, True, "test"] == 28
        assert counts[language, False, "tuning"] == 3
        assert counts[language, False, "test"] == 7
        assert counts[language, True, "final"] == 15
        assert counts[language, False, "final"] == 5


def test_sources_exist() -> None:
    articles = {document.id: document.articles for document in load_sources().documents}
    for question in QUESTIONS:
        for document_id, number in question.articles:
            assert number <= articles[document_id], question.id


def test_no_duplicates() -> None:
    assert len({q.id for q in QUESTIONS}) == len(QUESTIONS)
    assert len({normalise(q.question) for q in QUESTIONS}) == len(QUESTIONS)


def test_pairs_match_and_stay_in_one_split() -> None:
    pairs = defaultdict(list)
    for question in QUESTIONS:
        if question.pair_id:
            pairs[question.pair_id].append(question)
    assert len(pairs) == 10
    for pair_id, sides in pairs.items():
        assert sorted(q.language for q in sides) == ["ar", "en"], pair_id
        assert len({(q.split, q.answerable, frozenset(q.articles)) for q in sides}) == 1, pair_id


@pytest.mark.parametrize("question", QUESTIONS, ids=lambda q: q.id)
def test_language_and_reference_answer(question: Question) -> None:
    for text in (question.question, question.reference_answer):
        assert bool(re.search("[\u0621-\u064a]", text)) == (question.language == "ar")
    for fact in question.key_facts:
        assert has_fact(question.reference_answer, fact), fact


@pytest.mark.parametrize(
    "change",
    [
        {"surprise": 1},
        {"id": "ar-01"},
        {"sources": []},
        {"answerable": False},
        {"key_facts": [[]]},
        {"split": "train"},
    ],
)
def test_broken_question_is_an_error(change: dict[str, object]) -> None:
    good = next(q for q in QUESTIONS if q.id == "en-01").model_dump()
    with pytest.raises(ValidationError):
        Question.model_validate(good | change)
