from ..http import get_json
from ..models import Company, Job

PAGE = 100
MAX = 600


def fetch(c: Company) -> list[Job]:
    jobs, offset = [], 0
    while offset < MAX:
        url = ("https://www.amazon.jobs/en/search.json?normalized_country_code%5B%5D=IND"
               "&category%5B%5D=software-development&category%5B%5D=systems-quality-security-engineering"
               f"&result_limit={PAGE}&offset={offset}&sort=recent")
        data = get_json(url)
        batch = data.get("jobs", []) or []
        for j in batch:
            jobs.append(Job(
                company=c.name, title=j.get("title", ""),
                url="https://www.amazon.jobs" + j.get("job_path", ""),
                locations=[j.get("normalized_location") or j.get("location", ""), "India"],
                job_id=str(j.get("id_icims") or j.get("id", "")),
                posted=j.get("posted_date", ""),
                description=(j.get("description_short", "") + " " + j.get("basic_qualifications", "")),
                source="amazon"))
        offset += PAGE
        if len(batch) < PAGE or offset >= (data.get("hits") or 0):
            break
    return jobs
