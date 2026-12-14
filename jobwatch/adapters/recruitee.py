from ..http import get_json
from ..models import Company, Job
from ..text import strip_html


def fetch(c: Company) -> list[Job]:
    slug = c.params["slug"]
    data = get_json(f"https://{slug}.recruitee.com/api/offers/")
    jobs = []
    for j in data.get("offers", []):
        locs = [j.get("location", ""), j.get("country", "")]
        jobs.append(Job(
            company=c.name, title=j.get("title", ""), url=j.get("careers_url", ""),
            locations=[l for l in locs if l], job_id=str(j.get("id", "")),
            posted=(j.get("published_at") or "")[:10],
            description=strip_html(j.get("description")), source="recruitee"))
    return jobs
