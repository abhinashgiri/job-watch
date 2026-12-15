"""One watch run: fetch every company, filter, dedupe, score, alert, save."""
from __future__ import annotations

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone

from . import notify
from .adapters import ADAPTERS
from .discover import Discovery
from .experience import label as years_label, required_years
from .posted import age_hours, age_label
from .filters import Filters
from .models import Company, Job
from .registry import load_companies, load_config
from .score import Scorer
from .store import SeenStore

MAX_JOB_PUSHES = 40     # safety cap per run (ntfy rate limit); anything past it goes in one summary push
IST = timezone(timedelta(hours=5, minutes=30))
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
    too_senior: int = 0
    first_read: list[str] = field(default_factory=list)
    top: set = field(default_factory=set)        # companies whose roles always alert
    over_limit: int = 0                          # other roles held back by the daily limit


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


def _max_years(cfg: dict, profile_path: str) -> float | None:
    """Most years a posting may ask for: the profile wins over config.toml."""
    val = cfg.get("experience", {}).get("max_required_years")
    if os.path.exists(profile_path):
        try:
            import tomllib
            with open(profile_path, "rb") as f:
                val = tomllib.load(f).get("experience", {}).get("max_required", val)
        except Exception:
            pass
    return float(val) if val is not None else None


def top_companies(cfg: dict, companies: list[Company]) -> set[str]:
    """Companies listed (by name or group) in [shortlist]; their roles always alert."""
    sl = cfg.get("shortlist", {})
    groups = set(sl.get("groups", []))
    return set(sl.get("companies", [])) | {c.name for c in companies if c.group in groups}


def _load_daily(path: str) -> dict:
    today = datetime.now(IST).strftime("%Y-%m-%d")
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        if d.get("date") == today:
            return d
    except (OSError, ValueError):
        pass
    return {"date": today, "count": 0}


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
    scfg = cfg.get("score", {})
    profile_path = os.path.join(root, scfg.get("profile", "state/profile.toml"))
    scorer = Scorer(os.path.join(root, scfg.get("resume", "state/resume.txt")), profile_path)
    min_score = scfg.get("min_score", 0)
    max_years = _max_years(cfg, profile_path)
    max_age = cfg.get("alerts", {}).get("max_age_hours")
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

    # Skip postings that ask for more experience than you have room for.
    kept = []
    for j in rr.matches:
        yrs = required_years(j.description)
        if max_years is not None and yrs is not None and yrs > max_years:
            rr.too_senior += 1
            continue
        s, skills = scorer.score(j)
        rr.scores[j.key] = {"score": s, "skills": skills, "years": yrs, "age_h": age_hours(j.posted)}
        kept.append(j)
    rr.matches = kept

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
    # Roles the board says were posted longer ago than max_age_hours are
    # recorded quietly: alerts are only for fresh postings.
    stale = {j.key for j in rr.matches if max_age is not None
             and rr.scores[j.key]["age_h"] is not None and rr.scores[j.key]["age_h"] > max_age}
    rr.seeded += [j for j in rr.matches if j.key in stale and j not in store and j.company not in first]
    rr.new = [j for j in rr.matches if j not in store and j.company not in first and j.key not in stale
              and (rr.scores[j.key]["score"] is None or rr.scores[j.key]["score"] >= min_score)]
    rr.new.sort(key=lambda j: (-(rr.scores[j.key]["score"] or -1), j.company, j.title))

    # Roles at top companies always alert. Other roles share a daily limit
    # (IST day), best fit first; the rest are recorded quietly.
    rr.top = top_companies(cfg, companies)
    limit = cfg.get("alerts", {}).get("daily_limit")
    daily_path = os.path.join(state, "daily.json")
    daily = _load_daily(daily_path)
    others_sent = 0
    if limit is not None:
        room = max(0, limit - daily["count"])
        keep, held = [], []
        for j in rr.new:
            if j.company in rr.top:
                keep.append(j)
            elif room > 0:
                keep.append(j)
                room -= 1
                others_sent += 1
            else:
                held.append(j)
        rr.new, rr.over_limit = keep, len(held)
        rr.seeded += held
    else:
        others_sent = sum(1 for j in rr.new if j.company not in rr.top)

    if rr.new and notify_on:
        rr.notified = send_pushes(format_alerts(rr))

    # Only mark jobs as seen once an alert actually went out, so a failed or
    # missing push channel never swallows a job.
    if save_seen and (rr.notified or not rr.new):
        for j in rr.new:
            store.add(j, alerted=True)
        for j in rr.seeded:
            store.add(j, alerted=False)
        store.prune()
        store.save()
        if rr.notified and others_sent:
            daily["count"] += others_sent
            with open(daily_path, "w", encoding="utf-8") as f:
                json.dump(daily, f)
        _save_readable(readable_path, known | set(ok_keys.values()))
    if save_meta:
        disc.save()
        write_report(os.path.join(state, "last_run.json"), rr)
    return rr


def job_push(rr: RunResult, j: Job, rank: str = "") -> tuple[str, str, str]:
    """One role as one short push: (title, body, link).

    Kept short so the phone shows it without cutting it off: the title is just
    rank, fit and company; the body is the job title, one line of facts and the
    top skills. Tapping the push (or its Apply button) opens the posting."""
    info = rr.scores.get(j.key, {})
    fit = f"{info['score']}% " if info.get("score") is not None else ""
    star = "* " if j.company in rr.top else ""
    title = f"{rank}{star}{fit}{j.company}".strip()
    yrs = f"{info['years']:g}+ yrs" if info.get("years") is not None else ""
    age = info.get("age_h")
    when = "" if age is None else ("new" if age < 1 else f"{round(age)}h ago" if age < 48 else f"{round(age / 24)}d ago")
    city = (j.location_text or "").split(";")[0].split(",")[0].strip()[:24]
    facts = " | ".join(x for x in (city, yrs, when, f"pay {j.pay}" if j.pay else "") if x)
    lines = [j.title[:70], facts]
    if info.get("skills"):
        lines.append(", ".join(info["skills"][:4]))
    return title[:60], "\n".join(l for l in lines if l), j.url


def format_alerts(rr: RunResult) -> list[tuple[str, str, str]]:
    """One push per new role (best fit first), plus one summary past the safety cap."""
    pushes = [job_push(rr, j) for j in rr.new[:MAX_JOB_PUSHES]]
    rest = rr.new[MAX_JOB_PUSHES:]
    if rest:
        names = ", ".join(dict.fromkeys(j.company for j in rest))
        pushes.append((f"{len(rest)} more new roles", names[:180], rest[0].url))
    return pushes


def format_alert(rr: RunResult) -> tuple[str, str]:
    """Text of all pushes, for printing."""
    return "Job watch", "\n\n".join(f"{t}\n{b}\n{u}" for t, b, u in format_alerts(rr))


def send_pushes(pushes: list[tuple[str, str, str]]) -> list[str]:
    """Send in reverse so the best role ends up on top of the phone's list.
    Returns the channels the first-ranked push went out on ([] if it failed)."""
    sent = []
    for title, body, url in reversed(pushes):
        sent = notify.send(title, body, click=url)
        if not sent:
            return []
    return sent


def write_report(path: str, rr: RunResult) -> None:
    report = {
        "started": rr.started,
        "bootstrap": rr.bootstrap,
        "first_read": rr.first_read,
        "seeded": len(rr.seeded),
        "too_senior": rr.too_senior,
        "over_daily_limit": rr.over_limit,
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
