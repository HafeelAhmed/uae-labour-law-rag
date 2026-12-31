"""Answers every question of one split with the local model, scores the answers and saves results/.

Run: uv run python -m uae_rag.run_answers --split tuning
Each finished question is saved, so a stopped run continues where it was. Needs Ollama.
"""

import argparse
import hashlib
import json
import statistics
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import get_args

from uae_rag.answer import (
    NO_EVIDENCE,
    Answerer,
    ModelAnswer,
    Result,
    article,
    load_scope,
    make_answerer,
)
from uae_rag.evaluate_answers import Answer, citations_correct, is_accurate, score_answers
from uae_rag.evaluate_search import METHODS, RESULTS, git
from uae_rag.evaluation import QUESTIONS, Question, Split, load_questions
from uae_rag.files import write_atomic
from uae_rag.models import PASSAGES, Strict
from uae_rag.ollama import OllamaClient
from uae_rag.search import load_search
from uae_rag.settings import load_prompt, load_settings

CODE = ("src", "cpp", "config", "prompts", "evaluation", "pyproject.toml", "uv.lock")
LAW_TEXT = "[law text removed]"  # it is not ours to share


class Answered(Strict):
    """One finished question."""

    id: str
    result: Result
    seconds: float


def to_answer(result: Result) -> Answer:
    """The part of a result that is scored."""
    cited = [article(result.passages[n - 1]) for s in result.sentences for n in s.passages]
    return Answer(
        refused=result.status == "refused",
        text=" ".join(sentence.text for sentence in result.sentences),
        citations=list(dict.fromkeys(cited)),
    )


def answer_all(questions: Sequence[Question], answer: Answerer, progress: Path) -> list[Answered]:
    """Answer the questions that are not in the progress file yet, and add each one to it."""
    done = []
    if progress.exists():
        lines = progress.read_text(encoding="utf-8").splitlines()
        done = [Answered.model_validate_json(line) for line in lines]
    finished = {item.id for item in done}
    for question in questions:
        if question.id in finished:
            continue
        started = time.perf_counter()
        result = answer(question.question)
        if result.status == "search_only":
            raise SystemExit(f"The model stopped answering. Run again to continue. {result}")
        seconds = round(time.perf_counter() - started, 2)
        item = Answered(id=question.id, result=result, seconds=seconds)
        with progress.open("a", encoding="utf-8", newline="\n") as file:
            file.write(item.model_dump_json() + "\n")
        done.append(item)
        print(f"{question.id} {result.status} {seconds} s", flush=True)
    return done


def without_law_text(reply: str) -> str:
    """The model's reply without the passage words that it copied as evidence."""
    try:
        content = json.loads(reply)
    except ValueError:
        return LAW_TEXT
    if not isinstance(content, dict):
        return LAW_TEXT
    if str(content.get("evidence", "")).strip(" .").lower() not in NO_EVIDENCE:
        content["evidence"] = LAW_TEXT
    return json.dumps(content, ensure_ascii=False)


def evidence_spans(answer: Answer, result: Result) -> list[tuple[int, int]]:
    """Start and length of the copied evidence in each cited passage; (0, 0) if not exact."""
    if not answer.citations:
        return []
    evidence = ModelAnswer.model_validate_json(result.replies[-1]).evidence
    cited = [next(p for p in result.passages if article(p) == c) for c in answer.citations]
    starts = [p.text.find(evidence) for p in cited]
    return [(start, len(evidence)) if start >= 0 else (0, 0) for start in starts]


def detail(question: Question, item: Answered) -> dict[str, object]:
    """One question in the results file. Passage texts are left out: they are not ours to share."""
    answer, result = to_answer(item.result), item.result
    return {
        "id": question.id,
        "question": question.question,
        "answerable": question.answerable,
        "refused": answer.refused,
        "accurate": is_accurate(question, answer) if question.answerable else None,
        "citations_correct": (
            citations_correct(question, answer)
            if question.answerable and not answer.refused
            else None
        ),
        "text": answer.text,
        "citations": answer.citations,
        "expected": sorted(question.articles),
        "given_passages": [passage.id for passage in result.passages],
        "problems": result.problems,
        "replies": [without_law_text(reply) for reply in result.replies],
        "evidence_spans": evidence_spans(answer, result),
        "seconds": item.seconds,
        "prompt_tokens": result.prompt_tokens,
        "output_tokens": result.output_tokens,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--method", choices=METHODS, help="default: the one in config/answer.toml")
    parser.add_argument("--split", choices=get_args(Split), required=True)
    options = parser.parse_args()

    settings = load_settings()
    method = options.method or settings.search
    prompt = load_prompt(settings)
    model = OllamaClient(settings)
    digest = model.model_digest()
    # Read before the run, because files may change while it is going on.
    commit, changed = git("rev-parse", "HEAD"), bool(git("status", "--porcelain", "--", *CODE))
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (PASSAGES, QUESTIONS)}
    answer = make_answerer(
        load_search(method),
        model,
        prompt,
        {"en": load_scope("en"), "ar": load_scope("ar")},
        count=settings.passages,
        attempts=settings.attempts,
    )

    RESULTS.mkdir(exist_ok=True)
    name = f"answers-{method}-{options.split}"
    # The commit is in the name, so a run never continues with other code or settings.
    progress = RESULTS / f"{name}-{commit[:7]}.partial"
    if changed:
        progress.unlink(missing_ok=True)
    questions = [q for q in load_questions() if q.split == options.split]
    items = {item.id: item for item in answer_all(questions, answer, progress)}
    scores = score_answers(questions, {id_: to_answer(item.result) for id_, item in items.items()})
    seconds = [item.seconds for item in items.values()]
    report = {
        "format_version": 1,
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "questions_status": "Drafted for this project, not checked by a person yet.",
        "settings": {
            **settings.model_dump(),
            "search": method,
            "split": options.split,
            "model_digest": digest,
        },
        "sha256": hashes,
        "git_commit": commit,
        "uncommitted_changes": changed,
        "metrics": {group: score.model_dump() for group, score in scores.items()},
        "seconds_median": statistics.median(seconds),
        "seconds_max": max(seconds),
        "prompt_tokens": sum(item.result.prompt_tokens for item in items.values()),
        "output_tokens": sum(item.result.output_tokens for item in items.values()),
        "questions": [detail(question, items[question.id]) for question in questions],
    }
    content = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    write_atomic(RESULTS / f"{name}.json", content.encode())
    progress.unlink(missing_ok=True)
    for group, score in scores.items():
        shares = "  ".join(
            f"{metric} {value['hits']}/{value['n']}" for metric, value in score.model_dump().items()
        )
        print(f"{group:3}  {shares}")


if __name__ == "__main__":
    main()
