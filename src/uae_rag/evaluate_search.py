"""Scores a search method on the answerable questions of one split, and saves results/.

Run: uv run python -m uae_rag.evaluate_search --method bm25 --split tuning
"""

import argparse
import hashlib
import json
import subprocess
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import get_args

from uae_rag.evaluation import GROUPS, QUESTIONS, Question, Rate, Split, load_questions, rate
from uae_rag.files import write_atomic
from uae_rag.models import PASSAGES, ROOT, Passage, Strict

Search = Callable[[str, int], list[Passage]]

RESULTS = ROOT / "results"
METHODS = ("bm25", "embedding", "hybrid")
CUTOFFS = (1, 3, 5)
LIMIT = max(CUTOFFS)


class Ranked(Strict):
    """Position (from 1) of the first acceptable passage, or None if it is not in the first 5."""

    id: str
    rank: int | None
    same_language_rank: int | None
    found: list[str]


class SearchScores(Strict):
    """`mrr_at_5` is a mean and not a share, so it has no Wilson interval."""

    n: int
    hit_rate: dict[int, Rate]
    same_language_hit_rate: dict[int, Rate]
    mrr_at_5: float | None


def rank_question(question: Question, search: Search) -> Ranked:
    passages = search(question.question, LIMIT)[:LIMIT]
    hits = [
        (position, passage.language)
        for position, passage in enumerate(passages, start=1)
        if (passage.document_id, passage.article_number) in question.articles
    ]
    return Ranked(
        id=question.id,
        rank=next((position for position, _ in hits), None),
        same_language_rank=next((p for p, language in hits if language == question.language), None),
        found=[passage.id for passage in passages],
    )


def _hit_rates(ranks: Sequence[int | None]) -> dict[int, Rate]:
    return {k: rate([rank is not None and rank <= k for rank in ranks]) for k in CUTOFFS}


def score_search(
    questions: Sequence[Question], search: Search
) -> tuple[dict[str, SearchScores], list[Ranked]]:
    """Scores for all answerable questions, Arabic and English, and the rank of each question."""
    asked = [question for question in questions if question.answerable]
    ranked = [rank_question(question, search) for question in asked]
    scores: dict[str, SearchScores] = {}
    for group in GROUPS:
        chosen = [r for q, r in zip(asked, ranked, strict=True) if group in ("all", q.language)]
        reciprocal = [1 / r.rank if r.rank else 0.0 for r in chosen]
        scores[group] = SearchScores(
            n=len(chosen),
            hit_rate=_hit_rates([r.rank for r in chosen]),
            same_language_hit_rate=_hit_rates([r.same_language_rank for r in chosen]),
            mrr_at_5=sum(reciprocal) / len(reciprocal) if reciprocal else None,
        )
    return scores, ranked


def _git(*arguments: str) -> str:
    return subprocess.run(  # noqa: S603
        ["git", *arguments],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    ).stdout.strip()


def evaluate(method: str, split: Split, search: Search) -> dict[str, object]:
    """Score one method on one split and save results/search-<method>-<split>.json."""
    scores, ranked = score_search([q for q in load_questions() if q.split == split], search)
    result: dict[str, object] = {
        "format_version": 1,
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "questions_status": "Drafted for this project. Not written or checked by Hafeel yet.",
        "settings": {"method": method, "split": split, "limit": LIMIT},
        "sha256": {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (PASSAGES, QUESTIONS)
        },
        "git_commit": _git("rev-parse", "HEAD"),
        # Earlier result files do not change the code, so they do not count.
        "uncommitted_changes": bool(_git("status", "--porcelain", "--", ".", ":(exclude)results")),
        "metrics": {group: score.model_dump() for group, score in scores.items()},
        "questions": [r.model_dump() for r in ranked],
    }
    content = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    write_atomic(RESULTS / f"search-{method}-{split}.json", content.encode())
    for group, score in scores.items():
        hits = "  ".join(
            f"hit@{k} {r.rate:.2f} ({r.low:.2f}-{r.high:.2f})"
            for k, r in score.hit_rate.items()
            if r.rate is not None
        )
        print(f"{group:3}  n={score.n}  {hits}  mrr@5 {score.mrr_at_5 or 0:.2f}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--method", choices=METHODS, required=True)
    parser.add_argument("--split", choices=get_args(Split), required=True)
    arguments = parser.parse_args()
    if not PASSAGES.exists():
        raise SystemExit(f"{PASSAGES} is missing. Run: uv run python -m uae_rag.passages")
    from uae_rag.search import load_search  # loaded here, because a method may load a model

    evaluate(arguments.method, arguments.split, load_search(arguments.method))


if __name__ == "__main__":
    main()
