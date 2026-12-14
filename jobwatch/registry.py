"""Load companies.toml and config.toml."""
from __future__ import annotations

import tomllib

from .models import Company

RESERVED = {"name", "group", "ats", "note", "careers"}


def load_companies(path: str) -> list[Company]:
    with open(path, "rb") as f:
        raw = tomllib.load(f)
    out = []
    for row in raw.get("company", []):
        params = {k: v for k, v in row.items() if k not in RESERVED}
        if row.get("careers"):
            params["careers"] = row["careers"]
        out.append(Company(name=row["name"], ats=row.get("ats", "auto"),
                           group=row.get("group", ""), params=params, note=row.get("note", "")))
    names = [c.name.lower() for c in out]
    dupes = {n for n in names if names.count(n) > 1}
    if dupes:
        raise ValueError(f"duplicate companies in {path}: {sorted(dupes)}")
    return out


def load_config(path: str) -> dict:
    with open(path, "rb") as f:
        return tomllib.load(f)
