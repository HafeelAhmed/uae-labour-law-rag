"""Finds numbers with their units, and says which numbers of an answer a passage does not hold.

It compares numbers only. It cannot see a wrong "not", or a right number used for another rule.
"""

import re
from collections.abc import Iterable

from uae_rag._keyword import normalise

Quantity = tuple[int, str]  # the unit is "" if none was recognised, "article" for a reference

UNITS = {
    "day": "day days يوم يوما ايام",
    "week": "week weeks اسبوع اسبوعا اسابيع",
    "month": "month months شهر شهرا اشهر شهور",
    "year": "year years سنه سنوات سنين عاما اعوام",
    "hour": "hour hours ساعه ساعات",
    "dirham": "dirham dirhams aed درهم درهما دراهم",
    "percent": "percent",
}
UNIT = {word: unit for unit, words in UNITS.items() for word in words.split()}
# "a week" and "شهر" mean one without saying it.
SINGLE = set("day week month year hour يوم يوما اسبوع شهر سنه ساعه".split())
PAIR = {
    word: unit
    for unit, words in {
        "day": "يومان يومين",
        "week": "اسبوعان اسبوعين",
        "month": "شهران شهرين",
        "year": "سنتان سنتين عامان عامين",
        "hour": "ساعتان ساعتين",
    }.items()
    for word in words.split()
}
WORDS = {
    1: "one واحد واحده احد احدي",
    2: "two اثنان اثنين اثنا اثني اثنتان اثنتين",
    3: "three ثلاث ثلاثه ثلاثا",
    4: "four اربع اربعه اربعا",
    5: "five خمس خمسه خمسا",
    6: "six ست سته ستا",
    7: "seven سبع سبعه سبعا",
    8: "eight ثمان ثماني ثمانيه ثمانيا",
    9: "nine تسع تسعه تسعا",
    10: "ten عشر عشره",
    11: "eleven",
    12: "twelve",
    13: "thirteen",
    14: "fourteen",
    15: "fifteen",
    16: "sixteen",
    17: "seventeen",
    18: "eighteen",
    19: "nineteen",
    20: "twenty عشرون عشرين",
    30: "thirty ثلاثون ثلاثين",
    40: "forty اربعون اربعين",
    50: "fifty خمسون خمسين",
    60: "sixty ستون ستين",
    70: "seventy سبعون سبعين",
    80: "eighty ثمانون ثمانين",
    90: "ninety تسعون تسعين",
    200: "مايتا مايتي مايتان مايتين ميتان ميتين",
    **{
        n * 100: f"{word}مايه {word}ميه"
        for n, word in enumerate(("ثلاث", "اربع", "خمس", "ست", "سبع", "ثمان", "تسع"), start=3)
    },
}
VALUE = {word: value for value, words in WORDS.items() for word in words.split()}
SCALE = {
    **dict.fromkeys("hundred مايه ميه".split(), 100),
    **dict.fromkeys("thousand الف الاف الفا".split(), 1_000),
    **dict.fromkeys("million مليون ملايين مليونا".split(), 1_000_000),
}
REFERENCE = set(
    "article articles clause clauses paragraph no رقم رقمي ارقام الماده البند بند".split()
)
REFERENCE_AFTER = re.compile(r"of (this|the|article|federal)\b|من (هذ|الماده|المرسوم)")
# A unit does not belong to the number if one of these stands between them.
STOP = set("of from for in per each every to at within with after before by".split())
WITHIN = set("a an خلال لمده مده عن قبل".split())
PERCENT = re.compile(r"\b(?:بالمايه|بالميه|في المايه|في الميه|per cent)\b")


def _bare(word: str) -> str:
    """The word without the Arabic "and", "with", "for" and "the" that are written onto it."""
    if word in VALUE or word in SCALE or word in UNIT or word in PAIR or not word:
        return word
    return re.sub(r"^[وف]?[بل]?(?:ال|ل)?(?=..)", "", word)


def _words(text: str) -> list[str]:
    text = normalise(re.sub("[%٪]", " percent ", text))
    return PERCENT.sub("percent", text).split()


def _number(words: list[str], start: int) -> tuple[int, int]:
    """The value that starts here and the position after it: "one hundred and five" is 105."""
    if words[start].isdigit():
        # "300 thousand" is one number. "(100) one hundred" and "(1,000,000) million" are two.
        value = int(words[start])
        scale = SCALE.get(words[start + 1], 0) if start + 1 < len(words) else 0
        if value < 1000 <= scale:
            return value * scale, start + 2
        return value, start + 1
    total = current = 0
    at = start
    while at < len(words):
        word = words[at]
        if word in VALUE:
            current += VALUE[word]
        elif word in SCALE and SCALE[word] == 100:
            current = max(current, 1) * 100
        elif word in SCALE:
            total += max(current, 1) * SCALE[word]
            current = 0
        elif not (
            word == "and"
            and at > start
            and words[at - 1] in SCALE
            and at + 1 < len(words)
            and words[at + 1] in VALUE
        ):
            break
        at += 1
    return total + current, at


def _is_number(word: str) -> bool:
    return word.isdigit() or word in VALUE or word in SCALE


def _is_reference(words: list[str], start: int, end: int) -> bool:
    """Whether the digits name an article, a clause or the year of a law."""
    if not words[start].isdigit():
        return False
    before = words[start - 1] if start else ""
    if before in REFERENCE or REFERENCE_AFTER.match(" ".join(words[end : end + 2])):
        return True
    return before in ("of", "لسنه", "سنه") and 1900 < int(words[start]) < 2100


def _unit(words: list[str], after: int) -> str:
    """The unit of a number that ends before `after`: "(90) ninety continuous days" is days."""
    seen = 0
    for at, word in enumerate(words[after:], start=after):
        if word in UNIT:
            return UNIT[word]
        if _is_number(word) and not seen:
            continue  # the same number again, in words
        if word == "and" and words[at - 1] in SCALE:
            continue
        seen += 1
        # Between a number and its unit, English can have a few words and Arabic has none.
        if seen > 3 or word in STOP or not word.isascii() or _is_number(word):
            break
    return ""


def quantities(text: str) -> set[Quantity]:
    """Every number in the text, written as digits or as words. "One" needs a unit to count."""
    raw = _words(text)
    words = [_bare(word) for word in raw]
    found: set[Quantity] = set()
    in_list = -1  # position after the last reference: "Articles (58), (59) and (60)"
    at = 0
    while at < len(words):
        word = words[at]
        if word in PAIR:
            found.add((2, PAIR[word]))
        elif word in SINGLE and at and (raw[at - 1] in WITHIN or words[at - 1] == "one"):
            found.add((1, UNIT[word]))
        if not _is_number(word):
            at += 1
            continue
        value, end = _number(words, at)
        unit = _unit(words, end)
        listed = in_list == at or (in_list == at - 1 and raw[at - 1] in ("and", "و"))
        if _is_reference(raw, at, end) or (listed and word.isdigit() and not unit):
            found.add((value, "article"))
            in_list = end
        elif value != 1:
            before = words[at - 1] if at else ""
            found.add((value, unit or ("dirham" if before == "aed" else "")))
        elif words[at] == "one" and unit:
            found.add((1, unit))
        elif at and words[at - 1] in SINGLE and not words[at].isascii():
            found.add((1, UNIT[words[at - 1]]))  # أسبوع واحد
        elif words[at].isdigit():
            found.add((1, unit))
        at = end
    return found


def _support(article: int, text: str) -> set[Quantity]:
    """What a passage holds, without clause numbers and notes about later amendments."""
    text = re.sub(r"^\*.*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\d+\.", "", text, flags=re.MULTILINE)
    words = [_bare(word) for word in _words(text)]
    single = {
        (1, UNIT[word])
        for before, word in zip(["", *words], words, strict=False)
        if word in SINGLE and not _is_number(before)
    }
    return quantities(text) | single | {(article, "article")}


def unsupported(answer: str, passages: Iterable[tuple[int, str]]) -> list[str]:
    """Numbers of the answer that no passage (article number, text) holds with the same unit."""
    support = set().union(*(_support(article, text) for article, text in passages))
    held = {value for value, unit in support if not unit}
    return [
        f"{value} {unit}".strip()
        for value, unit in sorted(quantities(answer))
        # Without a unit on one side, only the number can be compared.
        if (value, unit) not in support
        and not (unit != "article" and value in held)
        and not (not unit and any(v == value and u != "article" for v, u in support))
    ]
