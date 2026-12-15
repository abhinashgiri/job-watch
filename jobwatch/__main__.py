"""CLI.

  python -m jobwatch run            fetch, alert on new matches, save state
  python -m jobwatch run --dry-run  fetch and print, no alert, no state change
  python -m jobwatch probe          which companies can be read, and match counts
  python -m jobwatch test-notify    send one test push
  python -m jobwatch shortlist      push the best-fit open roles (needs a profile), no state change
"""
from __future__ import annotations

import argparse
import os
import sys

from . import notify
from .registry import load_companies, load_config
from .runner import format_alert, job_push, run, send_pushes

ROOT = os.environ.get("JOBWATCH_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="jobwatch")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--only", nargs="*")
    p = sub.add_parser("probe")
    p.add_argument("--only", nargs="*")
    sub.add_parser("test-notify")
    sl = sub.add_parser("shortlist")
    sl.add_argument("--top", type=int, default=0)
    sl.add_argument("--min-score", type=int, default=None)
    a = ap.parse_args(argv)

    if a.cmd == "test-notify":
        if not notify.configured():
            print("No push channel set. Set NTFY_TOPIC (or TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID).")
            return 1
        print("sent via", notify.send("Job watch test", "If you can read this, alerts work."))
        return 0

    if a.cmd == "shortlist":
        cfg = load_config(os.path.join(ROOT, "config.toml")).get("shortlist", {})
        top_n = a.top or cfg.get("top", 10)
        min_score = a.min_score if a.min_score is not None else cfg.get("min_score", 0)
        max_age = cfg.get("max_age_hours", 36)
        allowed = set(cfg.get("companies", []))
        groups = set(cfg.get("groups", []))
        if groups:
            allowed |= {c.name for c in load_companies(os.path.join(ROOT, "companies.toml")) if c.group in groups}
        rr = run(ROOT, notify_on=False, save_seen=False, save_meta=False)
        if not any(v["score"] is not None for v in rr.scores.values()):
            print("no profile or resume found, so nothing can be scored; add the PROFILE_TOML secret")
            return 1
        picked = []
        for j in rr.matches:
            info = rr.scores[j.key]
            if allowed and j.company not in allowed:
                continue
            if info["age_h"] is None or info["age_h"] > max_age:
                continue
            if (info["score"] or 0) < min_score:
                continue
            picked.append(j)
        picked.sort(key=lambda j: (-(rr.scores[j.key]["score"] or 0), rr.scores[j.key]["age_h"]))
        undated = sum(1 for j in rr.matches if (not allowed or j.company in allowed) and rr.scores[j.key]["age_h"] is None)
        print(f"companies read: {sum(c.ok for c in rr.companies)}/{len(rr.companies)}   "
              f"open roles: {len(rr.matches)}   posted within {max_age}h: {len(picked)}   "
              f"roles with no posted date (left out): {undated}")
        top = picked[:top_n]
        if not top:
            print("nothing to send")
            return 0
        pushes = [job_push(rr, j, rank=f"#{i + 1} ") for i, j in enumerate(top)]
        print("pushes sent:", len(pushes), "via", send_pushes(pushes))
        return 0

    if a.cmd == "run" and not a.dry_run and not notify.configured():
        print("warning: no push channel configured; matches will be saved but not sent", file=sys.stderr)

    if a.cmd == "probe":
        rr = run(ROOT, notify_on=False, save_seen=False, save_meta=True, only=a.only)
    elif a.dry_run:
        rr = run(ROOT, notify_on=False, save_seen=False, save_meta=False, only=a.only)
    else:
        rr = run(ROOT, only=a.only)

    ok = [c for c in rr.companies if c.ok]
    bad = [c for c in rr.companies if not c.ok]
    print(f"companies read: {len(ok)}/{len(rr.companies)}   matches: {len(rr.matches)}   new: {len(rr.new)}")
    if rr.too_senior:
        print(f"skipped for asking more years than your limit: {rr.too_senior}")
    if rr.over_limit:
        print(f"held back by the hourly limit (not top companies): {rr.over_limit}")
    if rr.first_read:
        print(f"read for the first time (openings recorded quietly, {len(rr.seeded)} jobs): "
              + ", ".join(rr.first_read))
    if a.cmd == "probe":
        for c in sorted(rr.companies, key=lambda c: (not c.ok, c.name)):
            flag = "OK " if c.ok else "-- "
            extra = "" if c.ok else f"  {c.error}"
            unconf = "  (auto-found, confirm once)" if c.discovered and c.ok and not c.confirmed else ""
            print(f"{flag}{c.name:28} {c.ats:32} jobs={c.total:<5} match={c.matched:<4}{extra}{unconf}")
    elif rr.new and not os.environ.get("JOBWATCH_QUIET"):
        # JOBWATCH_QUIET keeps job details out of public CI logs.
        print("\n".join(format_alert(rr)))
    if bad and a.cmd == "run":
        print(f"\nunreadable this run ({len(bad)}): " + ", ".join(c.name for c in bad))
    if rr.notified:
        print("alert sent via", ", ".join(rr.notified))
    return 0


if __name__ == "__main__":
    sys.exit(main())
