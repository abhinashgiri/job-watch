"""Find which public board a company uses when companies.toml says ats = "auto".

Tries slug guesses on Greenhouse, Lever, Ashby, SmartRecruiters, Workable and
Recruitee. A hit is cached in state/discovered.json; a miss is retried after
MISS_RETRY_DAYS so new boards get picked up. Greenhouse hits are checked against
the board's own company name to avoid picking up an unrelated board with the
same slug. Other boards don't publish a name, so those hits are marked
"unconfirmed" in the probe report for a one-time look.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone

from .adapters import ADAPTERS, SLUG_ADAPTERS, greenhouse
from .http import FetchError
from .models import Company
from .text import slugify

MISS_RETRY_DAYS = 7


def slug_candidates(c: Company) -> list[str]:
    given = c.params.get("slugs") or []
    base = re.sub(r"\(.*?\)", "", c.name).strip()
    words = re.findall(r"[A-Za-z0-9]+", base.lower())
    cands = list(given) + [slugify(base), "-".join(words)]
    if len(words) > 1:
        cands.append(words[0])
    return [s for s in dict.fromkeys(cands) if s]


def _name_ok(company: str, board: str) -> bool:
    a, b = slugify(company), slugify(board)
    return bool(a and b) and (a in b or b in a or a[:5] == b[:5])


class Discovery:
    def __init__(self, path: str):
        self.path = path
        self.cache: dict = {}
        if os.path.exists(path):
            with open(path) as f:
                self.cache = json.load(f)

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(self.path, "w") as f:
            json.dump(self.cache, f, indent=1, sort_keys=True)

    def resolve(self, c: Company) -> Company | None:
        """Return a concrete Company (ats + slug) or None if no board found."""
        hit = self.cache.get(c.name)
        now = datetime.now(timezone.utc)
        if hit and hit.get("ats"):
            return Company(c.name, hit["ats"], c.group, {**c.params, "slug": hit["slug"]}, c.note)
        if hit and not hit.get("ats"):
            last = datetime.fromisoformat(hit["checked"])
            if now - last < timedelta(days=MISS_RETRY_DAYS):
                return None
        network_trouble = False
        for slug in slug_candidates(c):
            for ats in SLUG_ADAPTERS:
                trial = Company(c.name, ats, c.group, {**c.params, "slug": slug}, c.note)
                try:
                    jobs = ADAPTERS[ats](trial)
                except FetchError as e:
                    if not str(e).startswith("HTTP 4"):
                        network_trouble = True
                    continue
                if not jobs:
                    continue
                confirmed = None
                if ats == "greenhouse":
                    try:
                        confirmed = _name_ok(c.name, greenhouse.board_name(slug))
                    except FetchError:
                        confirmed = False
                    if not confirmed:
                        continue
                self.cache[c.name] = {"ats": ats, "slug": slug, "confirmed": confirmed,
                                      "checked": now.isoformat(timespec="seconds")}
                return trial
        # Only remember a miss when every board clearly said "not here" (HTTP 4xx).
        # A timeout or blocked network says nothing, so try again next run.
        if not network_trouble:
            self.cache[c.name] = {"ats": None, "checked": now.isoformat(timespec="seconds")}
        return None
