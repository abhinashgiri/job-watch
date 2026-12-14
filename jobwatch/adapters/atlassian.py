from ..http import get_json
from ..models import Company, Job
from ..text import strip_html


def fetch(c: Company) -> list[Job]:
    data = get_json("https://www.atlassian.com/endpoint/careers/listings")
    jobs = []
    for j in data:
        url = ((j.get("portalJobPost") or {}).get("portalUrl")) or \
            f"https://www.atlassian.com/company/careers/details/{j.get('id')}"
        jobs.append(Job(company=c.name, title=j.get("title", ""), url=url,
                        locations=list(j.get("locations") or []), job_id=str(j.get("id", "")),
                        description=strip_html(j.get("overview", "")), source="atlassian"))
    return jobs
