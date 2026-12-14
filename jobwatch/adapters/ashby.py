from ..http import get_json
from ..models import Company, Job


def fetch(c: Company) -> list[Job]:
    slug = c.params["slug"]
    data = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true")
    jobs = []
    for j in data.get("jobs", []):
        locs = [j.get("location", "")]
        locs += [s.get("location", "") for s in j.get("secondaryLocations", []) or []]
        addr = ((j.get("address") or {}).get("postalAddress") or {})
        if addr.get("addressCountry"):
            locs.append(addr["addressCountry"])
        comp = (j.get("compensation") or {}).get("compensationTierSummary") or ""
        jobs.append(Job(
            company=c.name, title=j.get("title", ""), url=j.get("jobUrl", ""),
            locations=[l for l in dict.fromkeys(locs) if l], job_id=j.get("id", ""),
            posted=(j.get("publishedAt") or "")[:10],
            description=j.get("descriptionPlain", ""), pay=comp, source="ashby"))
    return jobs
