"""Reads a PDF as lines of text in the order a person reads them.

The law PDFs show two book pages side by side. PDF text order is not reading order, so each line is
rebuilt from the position of its letters. Arabic lines go right to left, with numbers turned back.
"""

import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from pdfminer.converter import PDFPageAggregator
from pdfminer.layout import LTChar, LTContainer
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
from pdfminer.pdfpage import PDFPage
from pdfminer.utils import apply_matrix_pt

Language = Literal["en", "ar"]
Colour = Literal["red", "gold", "other"]

PAGE_MIDDLE = 419.5
FOOTER_HEIGHT = 30
SAME_LINE = 4.0  # points; lines are at least 10 points apart
MARK_SHIFT = 1.0  # these fonts print a vowel mark at the left edge of its letter
# Matched while the digits are still back to front, so "50،000" looks like "000،05".
NUMBER = re.compile(r"\d{3}(?:،\d{1,3})+|\d+(?:[.,]\d+)*")
# Stretch marks are decoration, except after a final "heh": the list label and the Hijri year sign.
STRETCH = re.compile("(?<![هـ])ـ+|(?<=ه)ـ+(?=[\u0621-\u063a\u0641-\u064a])")


@dataclass(frozen=True)
class Glyph:
    """One letter, or a joined pair of letters, and where it is on the page."""

    text: str
    x0: float
    x1: float
    y: float
    colour: Colour = "other"
    bold: bool = False


@dataclass(frozen=True)
class Line:
    """One printed line. `page` counts from 1; `half` is 0 for the first book page read."""

    page: int
    half: int
    y: float
    glyphs: tuple[Glyph, ...]
    language: Language

    @property
    def text(self) -> str:
        return line_text(self.glyphs, self.language)

    @property
    def colour(self) -> Colour:
        return next((g.colour for g in self.glyphs if g.text.strip()), "other")

    @property
    def bold(self) -> bool:
        return any(g.bold for g in self.glyphs)


class _Device(PDFPageAggregator):
    """Collects letters, leaving out those hidden by a clipping area.

    The English PDF holds hidden copies of text that runs on to the next page.
    """

    clip: tuple[float, float, float, float] | None = None

    def render_char(self, *args: Any, **kwargs: Any) -> float:
        width = super().render_char(*args, **kwargs)
        glyph = self.cur_item._objs[-1]
        if self.clip and isinstance(glyph, LTChar):
            x, y = (glyph.x0 + glyph.x1) / 2, (glyph.y0 + glyph.y1) / 2
            left, bottom, right, top = self.clip
            if not (left <= x <= right and bottom <= y <= top):
                self.cur_item._objs.pop()
        return width


class _Interpreter(PDFPageInterpreter):
    """pdfminer ignores clipping areas, so this passes them to the device."""

    device: _Device

    def init_state(self, ctm: Any) -> None:
        super().init_state(ctm)
        self.clips: list[tuple[float, float, float, float] | None] = []

    def do_q(self) -> None:
        super().do_q()
        self.clips.append(self.device.clip)

    def do_Q(self) -> None:
        super().do_Q()
        if self.clips:
            self.device.clip = self.clips.pop()

    def do_W(self) -> None:
        points = [
            apply_matrix_pt(self.ctm, (float(step[i]), float(step[i + 1])))
            for step in self.curpath
            for i in range(1, len(step) - 1, 2)
        ]
        if points:
            xs, ys = zip(*points, strict=True)
            # shortcut: a new area replaces the old one, use the overlap if a PDF ever nests them
            self.device.clip = (min(xs), min(ys), max(xs), max(ys))


def _letters(item: Any) -> Iterator[LTChar]:
    for child in item:
        if isinstance(child, LTChar):
            yield child
        elif isinstance(child, LTContainer):
            yield from _letters(child)


def _colour(value: Any) -> Colour:
    """Article numbers are red and titles are gold; everything else is black or white."""
    if not isinstance(value, tuple) or len(value) != 3 or not 0.5 < value[0] < 0.8:
        return "other"
    return "red" if value[1] < 0.2 else "gold"


def _glyph(char: LTChar) -> Glyph:
    text = char.get_text()
    if "\ufb00" <= text[0] <= "\ufb06":  # joined "fi", "ff" and similar
        text = unicodedata.normalize("NFKC", text)
    return Glyph(
        text=text,
        x0=char.x0,
        x1=char.x1,
        y=char.matrix[5],
        colour=_colour(char.graphicstate.ncolor),
        bold="Bold" in char.fontname,
    )


def line_text(glyphs: tuple[Glyph, ...], language: Language) -> str:
    """Join the glyphs of one line in reading order."""
    marks = [g for g in glyphs if g.text and all(unicodedata.combining(c) for c in g.text)]
    bases = [g for g in glyphs if g not in marks]
    bases.sort(key=lambda g: g.x0 if language == "en" else -g.x1)
    attached: dict[int, str] = {}
    for mark in marks:
        middle = (mark.x0 + mark.x1) / 2 + MARK_SHIFT
        nearest = min(
            (i for i, g in enumerate(bases) if g.text.isalpha() and g.text != "ـ"),
            key=lambda i: (
                max(bases[i].x0 - middle, middle - bases[i].x1, 0),
                abs((bases[i].x0 + bases[i].x1) / 2 - middle),
            ),
            default=None,
        )
        if nearest is not None:
            attached[nearest] = attached.get(nearest, "") + mark.text
    parts: list[str] = []
    for i, glyph in enumerate(bases):
        if i:
            before = bases[i - 1]
            gap = glyph.x0 - before.x1 if language == "en" else before.x0 - glyph.x1
            if gap > 2 and before.text.strip() and glyph.text.strip():
                parts.append(" ")
        letters, mark_text = glyph.text, attached.get(i, "")
        if mark_text and len(letters) == 2 and letters[0] != "ل":
            # In these PDFs the mark on a joined pair (yeh-meem, teh-hah) is on the first letter.
            parts.append(letters[0] + mark_text + letters[1])
        else:
            parts.append(letters + mark_text)
    text = "".join(parts)
    if language == "ar":
        text = STRETCH.sub("", NUMBER.sub(lambda m: m.group()[::-1], text))
        text = re.sub("ه\u0640+", "ه\u0640", text)
    return re.sub(r"\s+", " ", text).strip()


def to_lines(glyphs: list[Glyph], page: int, language: Language) -> list[Line]:
    """Split one PDF page into two book pages, then into lines from top to bottom."""
    lines: list[Line] = []
    halves = [
        [g for g in glyphs if g.x0 < PAGE_MIDDLE],
        [g for g in glyphs if g.x0 >= PAGE_MIDDLE],
    ]
    for half, members in enumerate(halves if language == "en" else reversed(halves)):
        rows: list[list[Glyph]] = []
        for glyph in sorted(members, key=lambda g: -g.y):
            # Page numbers are the only bold text at the bottom of the page.
            if glyph.y < FOOTER_HEIGHT and glyph.bold:
                continue
            if rows and rows[-1][0].y - glyph.y < SAME_LINE:
                rows[-1].append(glyph)
            else:
                rows.append([glyph])
        for row in rows:
            line = Line(page, half, row[0].y, tuple(row), language)
            if line.text:
                lines.append(line)
    return lines


def read_lines(path: Path, language: Language) -> list[Line]:
    """Every visible line of the PDF, in reading order."""
    manager = PDFResourceManager()
    device = _Device(manager, laparams=None)
    interpreter = _Interpreter(manager, device)
    lines: list[Line] = []
    with path.open("rb") as file:
        for number, page in enumerate(PDFPage.get_pages(file), start=1):
            device.clip = None
            interpreter.process_page(page)
            glyphs = [_glyph(char) for char in _letters(device.get_result())]
            lines += to_lines(glyphs, number, language)
    return lines
