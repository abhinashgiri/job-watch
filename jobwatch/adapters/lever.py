from ..http import get_json
from ..models import Company, Job


def fetch(c: Company) -> list[Job]:
    slug = c.params["slug"]
    host = "api.eu.lever.co" if c.params.get("eu") else "api.lever.co"
    data = get_json(f"https://{host}/v0/postings/{slug}?mode=json")
    jobs = []
    for j in data:
        cat = j.get("categories", {}) or {}
        locs = list(cat.get("allLocations") or []) or [cat.get("location", "")]
        if j.get("country"):
            locs.append(j["country"])
        pay = ""
        sr = j.get("salaryRange") or {}
        if sr.get("min") or sr.get("max"):
            pay = f"{sr.get('currency','')} {sr.get('min','')}-{sr.get('max','')} {sr.get('interval','')}".strip()
        jobs.append(Job(
            company=c.name, title=j.get("text", ""), url=j.get("hostedUrl", ""),
            locations=[l for l in locs if l], job_id=j.get("id", ""),
            posted=str(j.get("createdAt") or ""),
            description=j.get("descriptionPlain", "") + " " + " ".join(
                l.get("content", "") for l in j.get("lists", []) or []),
            pay=pay, source="lever"))
    return jobs
