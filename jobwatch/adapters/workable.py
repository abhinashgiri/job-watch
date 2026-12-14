from ..http import get_json
from ..models import Company, Job


def fetch(c: Company) -> list[Job]:
    slug = c.params["slug"]
    data = get_json(f"https://apply.workable.com/api/v1/widget/accounts/{slug}")
    jobs = []
    for j in data.get("jobs", []):
        locs = [", ".join(x for x in (j.get("city"), j.get("state"), j.get("country")) if x)]
        for l in j.get("locations", []) or []:
            locs.append(", ".join(x for x in (l.get("city"), l.get("country")) if x))
        jobs.append(Job(
            company=c.name, title=j.get("title", ""),
            url=j.get("url") or f"https://apply.workable.com/{slug}/j/{j.get('shortcode')}/",
            locations=[l for l in dict.fromkeys(locs) if l], job_id=j.get("shortcode", ""),
            posted=(j.get("published_on") or "")[:10], source="workable"))
    return jobs
