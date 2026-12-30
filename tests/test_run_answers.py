"""Saving and resuming a scoring run."""

from pathlib import Path

import pytest
from test_answer import LEAVE, NOTICE

from uae_rag.answer import Result, Sentence
from uae_rag.evaluation import Question
from uae_rag.run_answers import answer_all, detail, to_answer

QUESTIONS = [
    Question.model_validate(
        {
            "id": f"en-0{number}",
            "language": "en",
            "question": "Leave?",
            "answerable": True,
            "sources": [{"document_id": "decree-law-33-2021", "article_number": 29}],
            "reference_answer": "30 days",
            "key_facts": [["30"]],
            "topic": "leave",
            "split": "tuning",
            "pair_id": None,
            "may_be_outdated": False,
        }
    )
    for number in (1, 2)
]
RESULT = Result(
    language="en",
    status="answered",
    sentences=[Sentence(text="30 days.", passages=[1]), Sentence(text="Yes.", passages=[1])],
    passages=[LEAVE, NOTICE],
    problems=[],
    replies=["raw"],
    prompt_tokens=1,
    output_tokens=1,
)


def test_stopped_run_continues_without_asking_again(tmp_path: Path) -> None:
    progress = tmp_path / "run.partial"
    stopped = RESULT.model_copy(update={"status": "search_only"})
    replies = iter([RESULT, stopped])
    with pytest.raises(SystemExit, match="Run again"):
        answer_all(QUESTIONS, lambda question: next(replies), progress)
    asked: list[str] = []

    def answer(question: str) -> Result:
        asked.append(question)
        return RESULT

    done = answer_all(QUESTIONS, answer, progress)
    assert [item.id for item in done] == ["en-01", "en-02"]
    assert len(asked) == 1


def test_saved_detail_has_scores_but_no_passage_text(tmp_path: Path) -> None:
    item = answer_all(QUESTIONS[:1], lambda question: RESULT, tmp_path / "run.partial")[0]
    assert to_answer(item.result).citations == [("decree-law-33-2021", 29)]
    saved = detail(QUESTIONS[0], item)
    assert (saved["accurate"], saved["citations_correct"]) == (True, True)
    assert saved["replies"] == ["raw"]
    assert LEAVE.text not in str(saved)
