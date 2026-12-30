"""Search scores on a hand-made ranking, the saved file, and the command line."""

import json
import sys
from pathlib import Path

import pytest

from uae_rag import evaluate_search
from uae_rag.evaluation import load_questions
from uae_rag.layout import Language
from uae_rag.models import Passage

QUESTIONS = [q for q in load_questions() if q.id in ("en-01", "ar-01", "ar-02", "en-41")]
RIGHT = 9  # en-01 and ar-01 are answered by labour law Article 9, ar-02 by Article 30


def passage(article: int, language: Language, document: str = "decree-law-33-2021") -> Passage:
    return Passage(
        id=f"{document}/{language}/{article}/1",
        document_id=document,
        language=language,
        article_number=article,
        article_title="t",
        part=1,
        pages=[1],
        text="t",
        source_url="https://example.org",
    )


def fake_search(question: str, limit: int) -> list[Passage]:
    """en-01: right at 1. ar-01: right at 2 in English and at 4 in Arabic. Others: never."""
    other = passage(9, "ar", "cabinet-resolution-1-2022")  # right number, wrong document
    if question.startswith("How long can my company"):
        return [passage(RIGHT, "en")]
    if "التجربة" in question:
        return [other, passage(RIGHT, "en"), other, passage(RIGHT, "ar"), other]
    return [other] * 5 + [passage(30, "ar")]  # the sixth is over the limit


def test_scores_by_hand() -> None:
    scores, ranked = evaluate_search.score_search(QUESTIONS, fake_search)
    assert {r.id: (r.rank, r.same_language_rank) for r in ranked} == {
        "en-01": (1, 1),
        "ar-01": (2, 4),
        "ar-02": (None, None),
    }
    arabic = scores["ar"]
    assert arabic.n == 2
    assert [arabic.hit_rate[k].hits for k in (1, 3, 5)] == [0, 1, 1]
    assert [arabic.same_language_hit_rate[k].hits for k in (1, 3, 5)] == [0, 0, 1]
    assert arabic.mrr_at_5 == pytest.approx(0.25)  # (1/2 + 0) / 2


def test_unanswerable_questions_are_left_out() -> None:
    unanswerable = [q for q in load_questions() if not q.answerable]
    scores, ranked = evaluate_search.score_search(unanswerable, fake_search)
    assert ranked == []
    assert scores["all"].n == 0
    assert scores["all"].mrr_at_5 is None


def test_result_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    passages = tmp_path / "passages.jsonl"
    passages.write_text("x", encoding="utf-8")
    monkeypatch.setattr(evaluate_search, "PASSAGES", passages)
    monkeypatch.setattr(evaluate_search, "RESULTS", tmp_path / "results")
    evaluate_search.evaluate("bm25", "tuning", fake_search)
    saved = json.loads((tmp_path / "results/search-bm25-tuning.json").read_text(encoding="utf-8"))
    assert saved["settings"] == {"method": "bm25", "split": "tuning", "limit": 5}
    assert saved["metrics"]["all"]["n"] == len(saved["questions"]) == 24
    assert set(saved["sha256"]) == {"passages.jsonl", "questions.jsonl"}
    assert len(saved["git_commit"]) == 40
    assert isinstance(saved["uncommitted_changes"], bool)


def test_command_line_errors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["x", "--method", "magic", "--split", "tuning"])
    with pytest.raises(SystemExit):
        evaluate_search.main()
    monkeypatch.setattr(sys, "argv", ["x", "--method", "bm25", "--split", "tuning"])
    monkeypatch.setattr(evaluate_search, "PASSAGES", tmp_path / "missing.jsonl")
    with pytest.raises(SystemExit, match="is missing"):
        evaluate_search.main()
