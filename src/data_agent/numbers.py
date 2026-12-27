"""Checks that every number in an answer came from a query result."""

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass
from numbers import Number

import pandas as pd

SCALES = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "bn": 1e9, "billion": 1e9}
MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"
NUMBER = re.compile(
    r"(?<![\w.,/])(?P<sign>[-−–]?)(?P<pound>£?)(?P<digits>\d[\d,]*(?:\.\d+)?)"
    r"(?:\s?(?P<unit>%|percent\b|k\b|m\b|bn\b|thousand\b|million\b|billion\b))?(?![\w/])",
    re.IGNORECASE,
)
DATES = re.compile(
    rf"\b\d{{4}}-\d{{2}}(?:-\d{{2}})?\b|\b\d{{1,2}}(?:st|nd|rd|th)?(?:\s?[-–]\s?\d{{1,2}})?\s"
    rf"(?:{MONTHS})[a-z]*\b|\b(?:{MONTHS})[a-z]*\s\d{{1,2}}\b(?!,\d)|\b\d+(?:st|nd|rd|th)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Mention:
    text: str
    value: float
    precision: float  # half of the last digit shown, so £1.2 million covers 1.15 to 1.25
    percent: bool
    plain: bool  # no currency, unit, comma or decimal point


def find_numbers(text: str) -> list[Mention]:
    found = []
    for match in NUMBER.finditer(DATES.sub(" ", text.replace("\\", ""))):
        digits = match["digits"].rstrip(",")
        unit = (match["unit"] or "").lower()
        scale = SCALES.get(unit, 1.0)
        decimals = len(digits.split(".")[1]) if "." in digits else 0
        found.append(
            Mention(
                text=match[0].strip(),
                value=float(digits.replace(",", "")) * scale,
                precision=0.5 * 10**-decimals * scale,
                percent=unit in ("%", "percent"),
                plain=not (match["pound"] or unit or "," in digits or "." in digits),
            )
        )
    return found


def matches(mention: Mention, value: float) -> bool:
    """Compares sizes only, because "fell by 12%" and -12 mean the same thing."""
    options = [abs(value)] + ([abs(value) * 100] if mention.percent else [])
    allowed = mention.precision * 1.001 + 1e-9
    return any(abs(option - mention.value) <= allowed for option in options)


def values_in(tables: Iterable[pd.DataFrame]) -> tuple[list[float], str]:
    numbers, words = [], []
    for table in tables:
        for column in table.columns:
            for value in table[column].tolist():
                if isinstance(value, str):
                    words.append(value)
                elif isinstance(value, Number) and not isinstance(value, bool):
                    if math.isfinite(float(value)):
                        numbers.append(float(value))
        numbers.append(float(len(table)))
    return numbers, " | ".join(words)


def unsupported(answer: str, question: str, tables: Iterable[pd.DataFrame]) -> list[str]:
    """Returns the numbers in the answer that no query result supports."""
    numbers, words = values_in(tables)
    asked = {mention.value for mention in find_numbers(question)}
    problems = []
    for mention in find_numbers(answer):
        if mention.plain and (mention.value <= 12 or 1990 <= mention.value <= 2100):
            continue  # small counts such as "top 5", and years
        if mention.value in asked or re.search(rf"\b{re.escape(mention.text)}\b", words):
            continue
        if not any(matches(mention, value) for value in numbers):
            problems.append(mention.text)
    return list(dict.fromkeys(problems))
