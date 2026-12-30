"""Answers a question from the passages that were found. Code checks everything the model writes.

The model only writes sentences and passage numbers. Titles, article numbers, pages and links come
from the stored passages. A reply that fails a check is tried again, and then becomes a refusal.
"""

import json
import re
from collections.abc import Callable, Sequence
from typing import Any, Literal, Protocol

from pydantic import Field, ValidationError

from uae_rag._keyword import normalise
from uae_rag.layout import Language
from uae_rag.models import PASSAGES, Passage, Strict
from uae_rag.ollama import ModelUnavailableError, Reply
from uae_rag.search import Search, question_language

# Always given to the model: it lists the groups that the law does not cover.
SCOPE_ARTICLE = ("decree-law-33-2021", 3)
Group = Literal["none", "domestic", "government", "security_forces"]
# Written here and not by the model, so that this answer is always the same and always right.
EXCLUDED: dict[Language, dict[Group, str]] = {
    "en": {
        "domestic": "This law does not cover domestic workers, so I cannot answer from it.",
        "government": "This law does not cover federal and local government employees, "
        "so I cannot answer from it.",
        "security_forces": "This law does not cover the armed forces, police and security, "
        "so I cannot answer from it.",
    },
    "ar": {
        "domestic": "لا يسري هذا القانون على عمالة الخدمة المساعدة (العمالة المنزلية)، "
        "لذلك لا أستطيع الإجابة منه.",
        "government": "لا يسري هذا القانون على موظفي الجهات الحكومية الاتحادية والمحلية، "
        "لذلك لا أستطيع الإجابة منه.",
        "security_forces": "لا يسري هذا القانون على منتسبي القوات المسلحة والشرطة والأمن، "
        "لذلك لا أستطيع الإجابة منه.",
    },
}
LANGUAGE_NAMES: dict[Language, str] = {"en": "English", "ar": "Arabic"}
UNITS = {
    2: "two اثنان اثنين اثنتان اثنتين يومان يومين شهران شهرين سنتان سنتين عامان عامين "
    "ساعتان ساعتين اسبوعان اسبوعين",
    3: "three ثلاث ثلاثه",
    4: "four اربع اربعه",
    5: "five خمس خمسه",
    6: "six ست سته",
    7: "seven سبع سبعه",
    8: "eight ثمان ثماني ثمانيه",
    9: "nine تسع تسعه",
    10: "ten عشر عشره",
    12: "twelve",
    14: "fourteen",
    15: "fifteen",
    20: "twenty عشرون عشرين",
    30: "thirty ثلاثون ثلاثين",
    40: "forty اربعون اربعين",
    50: "fifty خمسون خمسين",
    60: "sixty ستون ستين",
    70: "seventy سبعون سبعين",
    80: "eighty ثمانون ثمانين",
    90: "ninety تسعون تسعين",
}
NUMBER_WORDS = {word: number for number, words in UNITS.items() for word in words.split()}


class Sentence(Strict):
    """`passages` are the numbers of the passages that support the text, counted from 1."""

    text: str = Field(min_length=1)
    passages: list[int]


class ModelAnswer(Strict):
    """What the model must send. Finding the evidence first makes it refuse better."""

    evidence: str
    refused: bool
    excluded_group: Group
    sentences: list[Sentence]


class Result(Strict):
    """`search_only` means that the model could not be reached and only passages were found."""

    language: Language
    status: Literal["answered", "refused", "search_only"]
    sentences: list[Sentence]
    passages: list[Passage]
    problems: list[str]  # why earlier tries were rejected
    replies: list[str]  # what the model wrote, unchanged, one per try
    prompt_tokens: int
    output_tokens: int


class Model(Protocol):
    def chat(self, messages: list[dict[str, str]], schema: dict[str, Any]) -> Reply: ...


Answerer = Callable[[str], Result]


def numbers(text: str) -> set[int]:
    """Numbers written as digits (Western or Arabic) or as common words. "One" is left out,
    because it is often not a number."""
    words = normalise(text).split()
    found = {int(digits) for word in words for digits in re.findall(r"\d+", word)}
    for word in words:
        # In Arabic "and" is written onto the next word: وثلاثين
        number = NUMBER_WORDS.get(word) or NUMBER_WORDS.get(word.removeprefix("و"))
        if number:
            found.add(number)
    return found


def shown(passage: Passage) -> str:
    """A passage as the model sees it."""
    return f"Article {passage.article_number}: {passage.article_title}\n{passage.text}"


def find_problem(answer: ModelAnswer, passages: Sequence[Passage], language: Language) -> str:
    """The first rule that the answer breaks, or an empty string."""
    if not answer.sentences:
        return "There is no sentence."
    for sentence in answer.sentences:
        if not sentence.passages:
            return f"No passage is given for: {sentence.text}"
        if not all(1 <= number <= len(passages) for number in sentence.passages):
            return f"Passage numbers must be between 1 and {len(passages)}."
        cited = " ".join(shown(passages[number - 1]) for number in sentence.passages)
        unknown = numbers(sentence.text) - numbers(cited)
        if unknown:
            listed = ", ".join(map(str, sorted(unknown)))
            return f"These numbers are not in the passages given for the sentence: {listed}."
        if question_language(sentence.text) != language:
            return f"Write in {LANGUAGE_NAMES[language]}."
    return ""


def explains_scope(answer: ModelAnswer, passages: Sequence[Passage]) -> bool:
    """Whether it answers from the article on who is covered, as in "Does this cover maids?"."""
    cited = {n for sentence in answer.sentences for n in sentence.passages}
    return not answer.refused and any(
        article(passage) == SCOPE_ARTICLE
        for n, passage in enumerate(passages, start=1)
        if n in cited
    )


def load_scope(language: Language) -> Passage:
    """The article that says who the law covers."""
    for line in PASSAGES.read_bytes().splitlines():
        passage = Passage.model_validate_json(line)
        if passage.language == language and article(passage) == SCOPE_ARTICLE:
            return passage
    raise ValueError(f"{PASSAGES} has no article {SCOPE_ARTICLE} in {language}")


def article(passage: Passage) -> tuple[str, int]:
    return passage.document_id, passage.article_number


def _message(question: str, passages: Sequence[Passage]) -> str:
    listed = "\n\n".join(
        f'<passage number="{n}">\n{shown(passage)}\n</passage>'
        for n, passage in enumerate(passages, start=1)
    )
    # json.dumps keeps the question inside quotes, whatever it contains.
    return f"Passages:\n\n{listed}\n\nQuestion: {json.dumps(question, ensure_ascii=False)}"


def make_answerer(
    search: Search,
    model: Model,
    prompt: str,
    scope: dict[Language, Passage],
    *,
    count: int,
    attempts: int,
) -> Answerer:
    """Build the function that answers one question."""

    def answer(question: str) -> Result:
        language = question_language(question)
        found = search(question, count)
        passages = found
        if not any(article(passage) == SCOPE_ARTICLE for passage in found):
            passages = [*found, scope[language]]
        scope_number = 1 + [article(passage) for passage in passages].index(SCOPE_ARTICLE)
        messages = [
            {"role": "system", "content": prompt.replace("{language}", LANGUAGE_NAMES[language])},
            {"role": "user", "content": _message(question, passages)},
        ]
        problems: list[str] = []
        replies: list[str] = []
        tokens = [0, 0]

        def result(
            status: Literal["answered", "refused", "search_only"], sentences: list[Sentence]
        ) -> Result:
            return Result(
                language=language,
                status=status,
                sentences=sentences,
                passages=passages,
                problems=problems,
                replies=replies,
                prompt_tokens=tokens[0],
                output_tokens=tokens[1],
            )

        for _ in range(attempts):
            try:
                reply = model.chat(messages, ModelAnswer.model_json_schema())
            except ModelUnavailableError as err:
                problems.append(str(err))
                return result("search_only", []).model_copy(update={"passages": found})
            tokens[0] += reply.prompt_eval_count
            tokens[1] += reply.eval_count
            text = reply.message.content
            replies.append(text)
            try:
                parsed = ModelAnswer.model_validate_json(text)
            except ValidationError:
                problem = "The reply is not JSON in the requested form."
            else:
                if parsed.excluded_group != "none" and not explains_scope(parsed, passages):
                    text = EXCLUDED[language][parsed.excluded_group]
                    return result("refused", [Sentence(text=text, passages=[scope_number])])
                if parsed.refused:
                    return result("refused", [])
                problem = find_problem(parsed, passages, language)
                if not problem:
                    return result("answered", parsed.sentences)
            problems.append(problem)
            messages += [
                {"role": "assistant", "content": text},
                {"role": "user", "content": f"Rejected. {problem} Send the corrected JSON."},
            ]
        return result("refused", [])

    return answer
