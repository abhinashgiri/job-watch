from ..http import post_json
from ..models import Company, Job


def fetch(c: Company) -> list[Job]:
    jobs, page = [], 0
    while page < 10:
        body = {"params": {"location": [{"country": "IND"}], "department": ["Engineering"]},
                "page": page, "limit": 50}
        data = post_json("https://www.uber.com/api/loadSearchJobsResults?localeCode=en", body,
                         headers={"x-csrf-token": "x"})
        res = ((data.get("data") or {}).get("results")) or []
        for j in res:
            locs = [", ".join(x for x in ((l or {}).get("city"), (l or {}).get("countryName")) if x)
                    for l in (j.get("allLocations") or [j.get("location")])]
            jobs.append(Job(company=c.name, title=j.get("title", ""),
                            url=f"https://www.uber.com/global/en/careers/list/{j.get('id')}/",
                            locations=[l for l in locs if l], job_id=str(j.get("id", "")),
                            description=j.get("description", "") or "", source="uber"))
        if len(res) < 50:
            break
        page += 1
    return jobs
