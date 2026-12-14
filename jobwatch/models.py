from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Job:
    company: str
    title: str
    url: str
    locations: list[str] = field(default_factory=list)
    job_id: str = ""
    posted: str = ""          # ISO date if the board gives one
    description: str = ""     # plain text, may be empty (used for scoring)
    pay: str = ""             # only if the posting lists it; never guessed
    source: str = ""          # adapter name

    @property
    def key(self) -> str:
        """Stable dedupe key: company + job id, falling back to the URL."""
        ident = self.job_id or self.url.split("?")[0].rstrip("/")
        return f"{self.company.lower()}::{ident}"

    @property
    def location_text(self) -> str:
        return "; ".join(l for l in self.locations if l) or "location not shown"


@dataclass
class Company:
    name: str
    ats: str                  # adapter name, or "auto" / "unsupported"
    group: str = ""
    params: dict = field(default_factory=dict)
    note: str = ""
