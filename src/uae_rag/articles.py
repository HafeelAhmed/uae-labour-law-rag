"""Finds the articles in the lines of a law PDF.

Article numbers are printed in bold red and titles in bold gold, so mentions of other articles in
the text are not mistaken for headings.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from uae_rag.layout import Language, Line, line_text
from uae_rag.models import Document

HEADING = re.compile(r"(?:Article|المادة) ?\( ?(\d+) ?\)")
TITLE_MARKS = "►◄ "
# List labels: "1.", "a.", an Arabic letter with a dot, a bullet. A few Arabic labels have no dot.
LABEL = re.compile(r"\d{1,2} ?\.|[a-z]\.|[\u0621-\u064a]\u0640? ?\.|[\u0621-\u0647] |•")
SENTENCE_END = (".", ":", "؛", ";")
PARAGRAPH_GAP = {"en": 14.0, "ar": 20.0}
SIGNATURE_GAP = 40.0
CENTRE_ERROR = 9.0

# The English PDF prints this title without its number. The Arabic PDF and the English contents
# page give it as Article 2.
TITLES_WITHOUT_NUMBER = {"Classification of Establishments": 2}

DEFINITIONS_ARTICLE = 1
DEFINITIONS_START = {"en": "otherwise:", "ar": "بغير ذلك"}
# Where the terms column ends, measured from the edge where reading starts.
TERM_COLUMN = {
    ("decree-law-33-2021", "en"): 79.0,
    ("cabinet-resolution-1-2022", "en"): 101.0,
    ("decree-law-33-2021", "ar"): 115.0,
    ("cabinet-resolution-1-2022", "ar"): 115.0,
}
READING_EDGE = {"en": (56.0, 476.0), "ar": (785.0, 366.0)}


class ArticleError(Exception):
    """The PDF does not have the articles it should have."""


@dataclass
class Paragraph:
    text: str
    page: int


@dataclass
class Article:
    document_id: str
    number: int
    title: str = ""
    lines: list[Line] = field(default_factory=list)
    notes: list[Paragraph] = field(default_factory=list)


def find_articles(
    lines: Iterable[Line], documents: list[Document], language: Language
) -> list[Article]:
    """Group the lines into articles and check that every expected article is there, in order."""
    articles: list[Article] = []
    current: Article | None = None
    remaining = list(documents)
    document = remaining.pop(0)
    shared_title = ""  # "Penalties" is printed once, above Articles 58 to 64
    in_note = False
    place = (0, 0)

    for line in lines:
        if (line.page, line.half) != place:
            place = (line.page, line.half)
            in_note = False
            if current and current.number == document.articles and current.lines:
                current = None  # the next document's cover and contents follow the last article

        gold = line.colour == "gold" and line.bold
        name = line.text.strip(TITLE_MARKS)
        starts_title = gold and line.text[0] in TITLE_MARKS
        heading = HEADING.match(line.text) if line.colour == "red" and line.bold else None
        number = int(heading[1]) if heading else None
        if starts_title and (current is None or current.title or current.lines):
            number = TITLES_WITHOUT_NUMBER.get(name)
            if number is None:
                shared_title, current = name, None
                continue

        if number is not None:
            if number == 1 and articles:
                if not remaining:
                    raise ArticleError(f"{language}: a second Article 1 in {document.id}")
                document = remaining.pop(0)
            current = Article(document.id, number)
            articles.append(current)
        if current is None:
            if articles and articles[-1].number != document.articles:
                raise ArticleError(f"{language}, page {line.page}: no article for: {line.text}")
        elif starts_title:
            current.title = shared_title = name
        elif gold and not current.lines:
            current.title += f" {name}"  # second line of a long title
        elif line.colour == "other" and not set(line.text) <= {"_"}:
            if _is_signature(current, line, document):
                current = None
                continue
            current.title = current.title or shared_title
            in_note = in_note or line.text.startswith("*")
            if in_note:
                _add_note(current, line)
            else:
                current.lines.append(line)

    _check_complete(articles, documents, language)
    return articles


def _add_note(article: Article, line: Line) -> None:
    """Notes about amendments are at the bottom of the page and start with a star."""
    if line.text.startswith("*"):
        article.notes.append(Paragraph(line.text, line.page))
    else:
        article.notes[-1].text += " " + line.text


def _is_signature(article: Article, line: Line, document: Document) -> bool:
    """The ruler's name and the date follow the last article after a wide gap."""
    if article.number != document.articles or not article.lines:
        return False
    return article.lines[-1].y - line.y > SIGNATURE_GAP


def _check_complete(articles: list[Article], documents: list[Document], language: Language) -> None:
    for document in documents:
        found = [a.number for a in articles if a.document_id == document.id]
        expected = list(range(1, document.articles + 1))
        if found != expected:
            missing = sorted(set(expected) - set(found))
            raise ArticleError(
                f"{document.id} ({language}): expected articles 1 to {document.articles} in order, "
                f"missing {missing}, found {found}"
            )
    for article in articles:
        if not article.title or not article.lines:
            raise ArticleError(
                f"{article.document_id} ({language}): Article {article.number} has no title or text"
            )


def paragraphs(article: Article, language: Language) -> list[Paragraph]:
    """Join printed lines into paragraphs: one for each list item, definition or block of text."""
    lines = article.lines
    definitions: list[Line] = []
    if article.number == DEFINITIONS_ARTICLE:
        for i, line in enumerate(lines):
            if DEFINITIONS_START[language] in line.text:
                lines, definitions = lines[: i + 1], lines[i + 1 :]
                break
    result: list[Paragraph] = []
    previous: Line | None = None
    for line in lines:
        text = line.text
        new_block = (
            previous is not None
            and (previous.page, previous.half) == (line.page, line.half)
            and previous.y - line.y > PARAGRAPH_GAP[language]
            and result[-1].text.endswith(SENTENCE_END)
        )
        if not result or LABEL.match(text) or new_block:
            result.append(Paragraph(text, line.page))
        else:
            result[-1].text += " " + text
        previous = line
    result += _definitions(definitions, TERM_COLUMN[(article.document_id, language)], language)
    return result + article.notes


def _definitions(lines: list[Line], width: float, language: Language) -> list[Paragraph]:
    """Read a two-column table of terms and meanings, one book page at a time."""
    result: list[Paragraph] = []
    for place in dict.fromkeys((line.page, line.half) for line in lines):
        edge = READING_EDGE[language][place[1]]
        terms: list[tuple[float, str]] = []
        meanings: list[tuple[float, str]] = []
        for line in lines:
            if (line.page, line.half) != place:
                continue
            term = tuple(g for g in line.glyphs if abs((g.x0 + g.x1) / 2 - edge) < width)
            meaning = tuple(g for g in line.glyphs if g not in term)
            if text := line_text(term, language):
                terms.append((line.y, text))
            if text := line_text(meaning, language).lstrip(": "):
                meanings.append((line.y, text))
        cells = _top_aligned(terms, meanings) if language == "en" else _centred(terms, meanings)
        for name, meaning_text in cells:
            result.append(Paragraph(f"{name.strip('•: ')}: {meaning_text}", place[0]))
    return result


def _top_aligned(
    terms: list[tuple[float, str]], meanings: list[tuple[float, str]]
) -> list[tuple[str, str]]:
    """English: a term starts beside the first line of its meaning and ends with a colon."""
    starts: list[tuple[float, str]] = []
    for y, text in terms:
        if starts and not starts[-1][1].endswith(":"):
            starts[-1] = (starts[-1][0], f"{starts[-1][1]} {text}")
        else:
            starts.append((y, text))
    cells = []
    for i, (y, name) in enumerate(starts):
        end = starts[i + 1][0] if i + 1 < len(starts) else float("-inf")
        cells.append((name, " ".join(t for my, t in meanings if end + 1 < my <= y + 4)))
    return cells


def _centred(
    terms: list[tuple[float, str]], meanings: list[tuple[float, str]]
) -> list[tuple[str, str]]:
    """Arabic: a term is about halfway down its meaning, and a meaning ends with a full stop."""
    cells = []
    rest = list(meanings)
    for y, name in terms:
        middles = [(rest[0][0] + line_y) / 2 for line_y, _ in rest]
        ends = [i for i, middle in enumerate(middles) if abs(middle - y) <= CENTRE_ERROR]
        if not ends:
            raise ArticleError(f"no meaning found for the term {name}")
        end = min(ends, key=lambda i: (not rest[i][1].endswith("."), abs(middles[i] - y)))
        cells.append((name, " ".join(text for _, text in rest[: end + 1])))
        rest = rest[end + 1 :]
    if rest:
        raise ArticleError(f"no term found for the meaning {rest[0][1]}")
    return cells
