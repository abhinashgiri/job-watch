"""Dedupe store: a JSON file of every job already alerted, keyed by company + job id.

A JSON file (not a database) so it can live in a git repo and be committed
back by the scheduled run.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timedelta, timezone

from .models import Job

KEEP_DAYS = 120


class SeenStore:
    def __init__(self, path: str):
        self.path = path
        self.data: dict[str, dict] = {}
        if os.path.exists(path):
            with open(path) as f:
                self.data = json.load(f)

    @property
    def empty(self) -> bool:
        return not self.data

    def __contains__(self, job: Job) -> bool:
        return job.key in self.data

    def add(self, job: Job, alerted: bool) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.data[job.key] = {"company": job.company, "title": job.title, "url": job.url,
                              "first_seen": now, "alerted": alerted}

    def prune(self) -> None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)
        self.data = {k: v for k, v in self.data.items()
                     if datetime.fromisoformat(v["first_seen"]) >= cutoff}

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.path) or ".")
        with os.fdopen(fd, "w") as f:
            json.dump(self.data, f, indent=1, sort_keys=True)
        os.replace(tmp, self.path)
