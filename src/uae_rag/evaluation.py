"""The test questions, and the rate with its interval that both evaluations use."""

from math import sqrt
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from uae_rag.layout import Language
from uae_rag.models import ROOT, Strict

QUESTIONS = ROOT / "evaluation" / "questions.jsonl"
Z_95 = 1.959964  # normal value for a 95% interval

Split = Literal["tuning", "test", "final"]
GROUPS: tuple[Literal["all"] | Language, ...] = ("all", "ar", "en")


class Source(Strict):
    document_id: str
    article_number: int = Field(gt=0)


class Question(Strict):
    """One test question. The fields are explained in evaluation/README.md."""

    id: str = Field(pattern=r"^(ar|en)-\d{2}$")
    language: Language
    question: str = Field(min_length=1)
    answerable: bool
    sources: list[Source]
    reference_answer: str = Field(min_length=1)
    key_facts: list[list[str]]
    topic: str = Field(min_length=1)
    split: Split
    pair_id: str | None
    may_be_outdated: bool

    @model_validator(mode="after")
    def check(self) -> Self:
        if not self.id.startswith(self.language):
            raise ValueError(f"{self.id}: the id does not match the language {self.language}")
        if self.answerable != bool(self.sources) or self.answerable != bool(self.key_facts):
            raise ValueError(f"{self.id}: only answerable questions have sources and key facts")
        if not all(variants and all(variants) for variants in self.key_facts):
            raise ValueError(f"{self.id}: a key fact is empty")
        return self

    @property
    def articles(self) -> set[tuple[str, int]]:
        return {(source.document_id, source.article_number) for source in self.sources}


class Rate(Strict):
    """A share of n cases, with its 95% Wilson interval. All None when n is 0."""

    n: int
    hits: int
    rate: float | None
    low: float | None
    high: float | None


def rate(outcomes: list[bool]) -> Rate:
    n, hits = len(outcomes), sum(outcomes)
    if not n:
        return Rate(n=0, hits=0, rate=None, low=None, high=None)
    share = hits / n
    scale = 1 + Z_95**2 / n
    centre = (share + Z_95**2 / (2 * n)) / scale
    half = Z_95 * sqrt(share * (1 - share) / n + Z_95**2 / (4 * n * n)) / scale
    return Rate(
        n=n, hits=hits, rate=share, low=max(0.0, centre - half), high=min(1.0, centre + half)
    )


def load_questions(path: Path = QUESTIONS) -> list[Question]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [Question.model_validate_json(line) for line in lines if line.strip()]
