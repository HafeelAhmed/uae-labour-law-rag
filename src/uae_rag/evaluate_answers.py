"""Scores answers against the reference: facts, citations and refusals. No model is used here.

Known weakness: an answer counts as correct when every key fact appears somewhere in its text.
- A wrong answer passes if it happens to hold the facts ("not 14 days" holds "14").
- A right answer fails if its wording is not among the accepted variants.
Yes-or-no questions are hit hardest. Read a sample of answers by hand before trusting the number.
"""

import re
import unicodedata
from collections.abc import Mapping, Sequence

from uae_rag.evaluation import GROUPS, Question, Rate, rate
from uae_rag.models import Strict

ARABIC_MARKS = re.compile(r"[\u0610-\u061a\u0640\u064b-\u065f\u0670]")
ARABIC_SPELLING = str.maketrans("أإآٱىةؤئ", "اااايهوي")
THOUSANDS = re.compile(r"(?<=\d)[,،٬](?=\d{3}(?!\d))")
DIGIT_BESIDE_LETTER = re.compile(r"(?<=\d)(?=[^\W\d])|(?<=[^\W\d])(?=\d)")
PUNCTUATION = re.compile(r"[^\w.]+|(?<!\d)\.|\.(?!\d)")
ARABIC_PREFIX = "[وف]?(?:لل|[بكل]?(?:ال)?)"  # and, so, for the, with, like, the


class Answer(Strict):
    """What the system returned for one question. Citations are (document_id, article_number)."""

    refused: bool
    text: str
    citations: list[tuple[str, int]]


class AnswerScores(Strict):
    """Each rate has its own n; see evaluation/README.md for the definitions."""

    answer_accuracy: Rate
    citation_correctness: Rate
    refusal_rate: Rate
    wrong_refusals: Rate


def normalise(text: str) -> str:
    """One spelling for digits, thousands, Arabic letter variants, case and punctuation."""
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"\d", lambda digit: str(int(digit[0])), text)
    text = ARABIC_MARKS.sub("", text).translate(ARABIC_SPELLING)
    text = re.sub("['’]", "", THOUSANDS.sub("", text))
    return " ".join(PUNCTUATION.sub(" ", DIGIT_BESIDE_LETTER.sub(" ", text)).split())


def has_fact(text: str, variants: Sequence[str]) -> bool:
    """Whether any variant is in the text as whole words. Arabic prefixes may differ."""
    text = normalise(text)
    for variant in map(normalise, variants):
        prefix = f"(?:{ARABIC_PREFIX})" if re.match("[\u0621-\u064a]", variant) else ""
        if re.search(rf"(?<![\w.]){prefix}{re.escape(variant)}(?![\w.])", text):
            return True
    return False


def is_accurate(question: Question, answer: Answer) -> bool:
    return not answer.refused and all(has_fact(answer.text, fact) for fact in question.key_facts)


def citations_correct(question: Question, answer: Answer) -> bool:
    return bool(answer.citations) and set(answer.citations) <= question.articles


def score_answers(
    questions: Sequence[Question], answers: Mapping[str, Answer]
) -> dict[str, AnswerScores]:
    """Scores for all questions, Arabic and English. `answers` is keyed by question id."""
    if {question.id for question in questions} != set(answers):
        raise ValueError("there must be exactly one answer for each question")
    scores: dict[str, AnswerScores] = {}
    for group in GROUPS:
        pairs = [(q, answers[q.id]) for q in questions if group in ("all", q.language)]
        answerable = [(q, a) for q, a in pairs if q.answerable]
        scores[group] = AnswerScores(
            answer_accuracy=rate([is_accurate(q, a) for q, a in answerable]),
            citation_correctness=rate(
                [citations_correct(q, a) for q, a in answerable if not a.refused]
            ),
            refusal_rate=rate([a.refused for q, a in pairs if not q.answerable]),
            wrong_refusals=rate([a.refused for _, a in answerable]),
        )
    return scores
