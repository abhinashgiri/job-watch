"""Title, level and location filters. All rules are plain regexes so they are
easy to read and tune in config.toml."""
from __future__ import annotations

import re

from .models import Job

INDIA = re.compile(
    r"\b(india|bharat|bengaluru|bangalore|hyderabad|secunderabad|pune|gurugram|gurgaon|"
    r"noida|greater noida|new delhi|delhi|ncr|chennai|mumbai|navi mumbai|thane|kolkata|"
    r"ahmedabad|gandhinagar|kochi|cochin|trivandrum|thiruvananthapuram|coimbatore|jaipur|"
    r"chandigarh|mohali|mysore|mysuru|indore|bhubaneswar|vadodara|nagpur|visakhapatnam)\b",
    re.I)
# "IN" / "IND" as a country code at the end of a location string
INDIA_CODE = re.compile(r"(,|\s|-)\s*(IN|IND)\s*$")
# ...but "IN" is also the US state code for Indiana.
US_CONTEXT = re.compile(r"\b(usa|united states|indiana|indianapolis|fort wayne|carmel|"
                        r"bloomington|evansville|south bend|west lafayette)\b", re.I)

ROLE = re.compile(
    r"\b(back[\s-]?end|platform|infra(structure)?|sre|site reliability|reliability|dev\s?ops|"
    r"devsecops|cloud|distributed systems?|systems? engineer|production engineer|"
    r"kubernetes|observability|storage|networking|compute|server[\s-]?side|api)\b", re.I)
GENERIC = re.compile(
    r"\b(software (development )?engineer|software developer|sde|swe|member of technical staff|"
    r"mts)\b", re.I)
EXCLUDE = re.compile(
    r"\b(front[\s-]?end|ui engineer|ios|android|mobile|flutter|react native|qa|quality assurance|"
    r"quality engineer|test engineer|sdet|automation test|tester|data analyst|business analyst|"
    r"data scientist|research scientist|"
    r"analyst|product manager|product owner|program manager|project manager|designer|"
    r"sales|account executive|recruit(er|ing)|marketing|intern(ship)?|apprentice|trainee|"
    r"graduate|new grad|campus|support engineer|customer support|technical writer|"
    r"solutions? (architect|consultant|engineer)|pre[\s-]?sales|field engineer|"
    r"hardware|asic|rtl|verification engineer|physical design|analog|silicon|firmware|"
    r"embedded|manager|director|head of|vice president|\bvp\b)\b", re.I)

# SDE2 and senior. Unlevelled titles are allowed by default (config).
LEVEL_OK = re.compile(
    r"\b(senior|sr\.?|ii|iii|2|3|sde[\s-]?(2|ii|3|iii)|swe[\s-]?(2|ii|3|iii)|l4|l5|l60|l61|l62|"
    r"ic2|ic3|p2|p3|level 2|level ii|mts[\s-]?(2|ii|3|iii)|lead)\b", re.I)
LEVEL_TOO_LOW = re.compile(
    r"(\b(junior|jr\.?|entry|associate|fresher)\b|\b(engineer|developer|sde|swe)[\s-]*(i|1)\b(?![\s-]*(i|1)))",
    re.I)
LEVEL_TOO_HIGH = re.compile(r"\b(staff|principal|distinguished|fellow|architect)\b", re.I)


class Filters:
    def __init__(self, cfg: dict | None = None):
        cfg = cfg or {}
        self.allow_unlevelled = cfg.get("allow_unlevelled", True)
        self.allow_staff = cfg.get("allow_staff", False)
        self.require_role_word = cfg.get("require_role_word", False)
        self.extra_exclude = [re.compile(x, re.I) for x in cfg.get("extra_exclude", [])]
        self.extra_include = [re.compile(x, re.I) for x in cfg.get("extra_include", [])]

    def location_ok(self, job: Job) -> bool:
        for loc in job.locations:
            if INDIA.search(loc):
                return True
            if INDIA_CODE.search(loc) and not US_CONTEXT.search(loc):
                return True
        return False

    def title_ok(self, title: str) -> bool:
        t = title.strip()
        if any(x.search(t) for x in self.extra_include):
            return True
        if EXCLUDE.search(t) or any(x.search(t) for x in self.extra_exclude):
            return False
        has_role = bool(ROLE.search(t))
        if not has_role and (self.require_role_word or not GENERIC.search(t)):
            return False
        if LEVEL_TOO_LOW.search(t):
            return False
        if LEVEL_TOO_HIGH.search(t) and not self.allow_staff:
            return False
        if LEVEL_OK.search(t):
            return True
        return self.allow_unlevelled

    def match(self, job: Job) -> bool:
        return self.title_ok(job.title) and self.location_ok(job)


_default = Filters()


def title_matches(title: str) -> bool:
    """Cheap pre-check used by adapters before extra detail requests."""
    return _default.title_ok(title)
