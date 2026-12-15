"""Gem job boards (jobs.gem.com/<slug>).

params: slug = "promptql"
"""
from ..http import get_json
from ..models import Company, Job
from ..text import strip_html


def _loc(j: dict) -> list[str]:
    out = []
    loc = j.get("location")
    if isinstance(loc, dict) and loc.get("name"):
        out.append(loc["name"])
    elif isinstance(loc, str) and loc:
        out.append(loc)
    for o in j.get("offices") or []:
        name = o.get("name") or o.get("location", {}).get("name") if isinstance(o, dict) else None
        if name:
            out.append(name)
    return out


def fetch(c: Company) -> list[Job]:
    data = get_json(f"https://api.gem.com/job_board/v0/{c.params['slug']}/job_posts/")
    jobs = []
    for j in data if isinstance(data, list) else []:
        jobs.append(Job(
            company=c.name, title=j.get("title", ""), url=j.get("absolute_url", ""),
            locations=_loc(j), job_id=str(j.get("id", "")),
            posted=(j.get("first_published_at") or j.get("created_at") or "")[:10],
            description=j.get("content_plain") or strip_html(j.get("content")), source="gem"))
    return jobs
