from ..http import get_json
from ..models import Company, Job

PAGE = 100


def fetch(c: Company) -> list[Job]:
    slug = c.params["slug"]
    jobs, offset = [], 0
    while True:
        data = get_json(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings"
                        f"?country=in&limit={PAGE}&offset={offset}")
        content = data.get("content", [])
        for j in content:
            loc = j.get("location", {}) or {}
            locs = [loc.get("fullLocation") or ", ".join(
                x for x in (loc.get("city"), loc.get("region"), loc.get("country")) if x)]
            if loc.get("country", "").lower() == "in":
                locs.append("India")
            jobs.append(Job(
                company=c.name, title=j.get("name", ""),
                url=f"https://jobs.smartrecruiters.com/{slug}/{j.get('id')}",
                locations=[l for l in locs if l], job_id=str(j.get("id", "")),
                posted=(j.get("releasedDate") or "")[:10], source="smartrecruiters"))
        offset += PAGE
        if not content or offset >= data.get("totalFound", 0) or offset >= 1000:
            break
    return jobs
