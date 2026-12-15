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
from .runner import _line, format_alert, run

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
    sl.add_argument("--top", type=int, default=20)
    sl.add_argument("--min-score", type=int, default=50)
    a = ap.parse_args(argv)

    if a.cmd == "test-notify":
        if not notify.configured():
            print("No push channel set. Set NTFY_TOPIC (or TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID).")
            return 1
        print("sent via", notify.send("Job watch test", "If you can read this, alerts work."))
        return 0

    if a.cmd == "shortlist":
        rr = run(ROOT, notify_on=False, save_seen=False, save_meta=False)
        scored = [j for j in rr.matches if (rr.scores[j.key]["score"] or 0) >= a.min_score]
        scored.sort(key=lambda j: (-rr.scores[j.key]["score"], j.company, j.title))
        print(f"companies read: {sum(c.ok for c in rr.companies)}/{len(rr.companies)}   "
              f"open roles: {len(rr.matches)}   at {a.min_score}%+ fit: {len(scored)}")
        if not any(v["score"] is not None for v in rr.scores.values()):
            print("no profile or resume found, so nothing can be scored; add the PROFILE_TOML secret")
            return 1
        top = scored[:a.top]
        for k in range(0, len(top), 10):
            chunk = top[k:k + 10]
            title = f"Best-fit roles to apply to ({k + 1}-{k + len(chunk)} of {len(scored)})"
            print("sent via", notify.send(title, "\n".join(_line(rr, j) for j in chunk), click=chunk[0].url))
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
