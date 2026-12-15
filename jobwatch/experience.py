"""Read how many years of experience a posting asks for.

required_years("5+ years of experience building backend services") -> 5.0
required_years("3-5 yrs exp")                                        -> 3.0
Returns None when the posting doesn't say. Skill-specific asks ("2+ years
with Kubernetes") count too; the highest required figure wins, while lines
marked preferred / nice to have / bonus are ignored.
"""
from __future__ import annotations

import re

_NUM = r"(\d{1,2}(?:\.\d)?)"
YEARS = re.compile(
    r"(?<![\d.])" + _NUM + r"\s*(?:\+|plus)?\s*"
    r"(?:(?:-|–|—|to)\s*" + _NUM + r"\s*\+?\s*)?"
    r"(?:years?|yrs?)\b", re.I)
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
         "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15}
WORD_YEARS = re.compile(r"\b(" + "|".join(WORDS) + r")\s*\+?\s*(?:\(\d+\)\s*)?(?:years?|yrs?)\b", re.I)
EXP_NEAR = re.compile(r"experience|exp\b|expertise|industry|professional|hands[- ]on|working|"
                      r"background|track record|in (?:software|backend|engineering)", re.I)
SOFT = re.compile(r"prefer|nice[- ]to[- ]have|bonus|ideally|good to have|a plus|desirable", re.I)
NOT_EXP = re.compile(r"(?:year|yr)s?\s+(?:old|of age|warranty|contract|term)|anniversary|"
                     r"founded|in business|since \d{4}|for (?:over|more than) \d+ years,? we", re.I)
_SPLIT = re.compile(r"(?<=[.;•])\s+|\n+\s*(?:[-*•]\s+)?")


def required_years(text: str) -> float | None:
    if not text:
        return None
    best = None
    for part in _SPLIT.split(text):
        if not part or SOFT.search(part) or NOT_EXP.search(part):
            continue
        hits = [(float(m.group(1)), m.end(), m.start()) for m in YEARS.finditer(part)]
        hits += [(float(WORDS[m.group(1).lower()]), m.end(), m.start())
                 for m in WORD_YEARS.finditer(part)]
        for low, end, start in hits:
            window = part[max(0, start - 50):end + 90]
            if low > 25 or not EXP_NEAR.search(window):
                continue
            best = low if best is None else max(best, low)
    return best


def label(years: float | None) -> str:
    if years is None:
        return ""
    return f"asks {years:g}+ yrs"
