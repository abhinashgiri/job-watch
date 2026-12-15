from ..http import get_json
from ..models import Company, Job
from ..text import strip_html

API = "https://boards-api.greenhouse.io/v1/boards/{slug}"


def board_name(slug: str) -> str:
    return get_json(API.format(slug=slug)).get("name", "")


def fetch(c: Company) -> list[Job]:
    slug = c.params["slug"]
    data = get_json(API.format(slug=slug) + "/jobs?content=true")
    jobs = []
    for j in data.get("jobs", []):
        locs = [j.get("location", {}).get("name", "")]
        for o in j.get("offices", []) or []:
            locs.append(o.get("location") or o.get("name") or "")
        jobs.append(Job(
            company=c.name, title=j.get("title", ""), url=j.get("absolute_url", ""),
            locations=[l for l in dict.fromkeys(locs) if l], job_id=str(j.get("id", "")),
            posted=j.get("first_published") or "",   # updated_at is not the post date
            description=strip_html(j.get("content")), source="greenhouse"))
    return jobs
