"""One watch run: fetch every company, filter, dedupe, score, alert, save."""
from __future__ import annotations

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

from . import notify
from .adapters import ADAPTERS
from .discover import Discovery
from .filters import Filters
from .models import Company, Job
from .registry import load_companies, load_config
from .score import Scorer
from .store import SeenStore

MAX_LINES = 10
FILTER_KEYS = ("allow_unlevelled", "allow_staff", "require_role_word")


@dataclass
class CompanyResult:
    name: str
    group: str
    ats: str
    ok: bool
    total: int = 0
    matched: int = 0
    error: str = ""
    careers: str = ""
    seconds: float = 0.0
    discovered: bool = False
    confirmed: bool | None = None


@dataclass
class RunResult:
    started: str
    companies: list[CompanyResult] = field(default_factory=list)
    matches: list[Job] = field(default_factory=list)
    new: list[Job] = field(default_factory=list)
    scores: dict = field(default_factory=dict)
    notified: list[str] = field(default_factory=list)
    bootstrap: bool = False
    seeded: list[Job] = field(default_factory=list)
    first_read: list[str] = field(default_factory=list)


def _fetch_one(c: Company, disc: Discovery) -> tuple[CompanyResult, list[Job]]:
    t0 = time.time()
    res = CompanyResult(c.name, c.group, c.ats, ok=False, careers=c.params.get("careers", ""))
    try:
        if c.ats == "unsupported":
            res.error = c.note or "no public job feed; check the careers page by hand"
            return res, []
        target = c
        if c.ats == "auto":
            target = disc.resolve(c)
            res.discovered = True
            if target is None:
                res.error = "no public board found (tried Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Recruitee)"
                return res, []
            res.ats = f"auto:{target.ats}/{target.params['slug']}"
            res.confirmed = disc.cache.get(c.name, {}).get("confirmed")
        if target.ats not in ADAPTERS:
            res.error = f"unknown ats '{target.ats}'"
            return res, []
        jobs = ADAPTERS[target.ats](target)
        res.ok, res.total = True, len(jobs)
        return res, jobs
    except Exception as e:  # one bad company never stops the run
        res.error = str(e)[:300]
        return res, []
    finally:
        res.seconds = round(time.time() - t0, 1)


def _load_readable(path: str, store: SeenStore) -> set[str]:
    if os.path.exists(path):
        with open(path) as f:
            return set(json.load(f))
    # first run with this file: trust every company that already has jobs on record
    return {f"{v['company']}|*" for v in store.data.values()}


def _save_readable(path: str, keys: set[str]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        json.dump(sorted(keys), f, indent=1)


def run(root: str, *, notify_on: bool = True, save_seen: bool = True, save_meta: bool = True,
        only: list[str] | None = None, workers: int = 12) -> RunResult:
    cfg = load_config(os.path.join(root, "config.toml"))
    companies = load_companies(os.path.join(root, "companies.toml"))
    if only:
        wanted = {o.lower() for o in only}
        companies = [c for c in companies if c.name.lower() in wanted]
    state = os.path.join(root, cfg.get("state_dir", "state"))
    filt = Filters(cfg.get("filters", {}))
    scorer = Scorer(os.path.join(root, cfg.get("score", {}).get("resume", "state/resume.txt")))
    min_score = cfg.get("score", {}).get("min_score", 0)
    store = SeenStore(os.path.join(state, "seen.json"))
    disc = Discovery(os.path.join(state, "discovered.json"))

    fcfg = cfg.get("filters", {})
    per_company = {}
    for c in companies:
        over = {k: c.params[k] for k in FILTER_KEYS if k in c.params}
        if over:
            per_company[c.name] = Filters({**fcfg, **over})

    rr = RunResult(started=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(_fetch_one, c, disc) for c in companies]
        for f in as_completed(futs):
            res, jobs = f.result()
            f_ = per_company.get(res.name, filt)
            hits = [j for j in jobs if f_.match(j)]
            res.matched = len(hits)
            rr.companies.append(res)
            rr.matches.extend(hits)

    # de-duplicate within the run (same job listed twice)
    uniq = {}
    for j in rr.matches:
        uniq.setdefault(j.key, j)
    rr.matches = list(uniq.values())

    for j in rr.matches:
        s, skills = scorer.score(j)
        rr.scores[j.key] = {"score": s, "skills": skills}

    rr.bootstrap = store.empty
    # A company read for the first time (newly fixed, or its board moved) has
    # its current openings recorded quietly, so only later postings alert.
    readable_path = os.path.join(state, "readable.json")
    known = _load_readable(readable_path, store)
    ok_keys = {r.name: f"{r.name}|{r.ats}" for r in rr.companies if r.ok}
    if not rr.bootstrap:
        rr.first_read = sorted(n for n, k in ok_keys.items()
                               if k not in known and f"{n}|*" not in known)
    first = set(rr.first_read)
    rr.seeded = [j for j in rr.matches if j.company in first and j not in store]
    rr.new = [j for j in rr.matches if j not in store and j.company not in first
              and (rr.scores[j.key]["score"] is None or rr.scores[j.key]["score"] >= min_score)]
    rr.new.sort(key=lambda j: (-(rr.scores[j.key]["score"] or -1), j.company, j.title))

    if rr.new and notify_on:
        title, body = format_alert(rr)
        rr.notified = notify.send(title, body, click=rr.new[0].url)

    # Only mark jobs as seen once an alert actually went out, so a failed or
    # missing push channel never swallows a job.
    if save_seen and (rr.notified or not rr.new):
        for j in rr.new:
            store.add(j, alerted=True)
        for j in rr.seeded:
            store.add(j, alerted=False)
        store.prune()
        store.save()
        _save_readable(readable_path, known | set(ok_keys.values()))
    if save_meta:
        disc.save()
        write_report(os.path.join(state, "last_run.json"), rr)
    return rr


def format_alert(rr: RunResult) -> tuple[str, str]:
    n = len(rr.new)
    if rr.bootstrap:
        title = f"Job watch is live: {n} open roles match today"
    else:
        title = f"{n} new {'role' if n == 1 else 'roles'} for you"
    lines = []
    for j in rr.new[:MAX_LINES]:
        sc = rr.scores.get(j.key, {}).get("score")
        tag = f" [{sc}% match]" if sc is not None else ""
        pay = f" | pay: {j.pay}" if j.pay else " | pay unlisted"
        lines.append(f"• {j.company}: {j.title} ({j.location_text}){tag}{pay}\n  {j.url}")
    if n > MAX_LINES:
        lines.append(f"…and {n - MAX_LINES} more in state/last_run.json")
    return title, "\n".join(lines)


def write_report(path: str, rr: RunResult) -> None:
    report = {
        "started": rr.started,
        "bootstrap": rr.bootstrap,
        "first_read": rr.first_read,
        "seeded": len(rr.seeded),
        "notified": rr.notified,
        "readable": sorted([c.name for c in rr.companies if c.ok]),
        "unreadable": sorted([{"company": c.name, "why": c.error, "careers": c.careers}
                              for c in rr.companies if not c.ok], key=lambda x: x["company"]),
        "companies": sorted([asdict(c) for c in rr.companies], key=lambda x: x["name"]),
        "new": [{**asdict(j), "description": "", **rr.scores.get(j.key, {})} for j in rr.new],
        "all_matches": [{"company": j.company, "title": j.title, "url": j.url,
                         "locations": j.locations} for j in rr.matches],
    }
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(report, f, indent=1)
