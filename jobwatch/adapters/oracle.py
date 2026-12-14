"""Oracle Recruiting Cloud (Oracle, JPMorgan, Nokia, ...).

params: host = "jpmc.fa.oraclecloud.com", site = "CX_1001"
"""
from urllib.parse import quote

from ..http import get_json
from ..models import Company, Job

QUERIES = ["software engineer", "site reliability", "devops", "platform engineer", "infrastructure"]
PAGE = 25
MAX = 150


def fetch(c: Company) -> list[Job]:
    p = c.params
    seen, jobs = set(), []
    for q in p.get("queries", QUERIES):
        offset = 0
        while offset < MAX:
            finder = (f"findReqs;siteNumber={p['site']},facetsList=NONE,limit={PAGE},"
                      f"offset={offset},keyword=\"{q}\",location=\"India\"")
            url = (f"https://{p['host']}/hcmRestApi/resources/latest/recruitingCEJobRequisitions"
                   f"?onlyData=true&expand=requisitionList.secondaryLocations&finder={quote(finder, safe='=;,')}")
            items = get_json(url).get("items", [])
            reqs = items[0].get("requisitionList", []) if items else []
            for j in reqs:
                jid = str(j.get("Id", ""))
                if jid in seen:
                    continue
                seen.add(jid)
                locs = [j.get("PrimaryLocation", "")] + [
                    s.get("Name", "") for s in j.get("secondaryLocations", []) or []]
                jobs.append(Job(
                    company=c.name, title=j.get("Title", ""),
                    url=f"https://{p['host']}/hcmUI/CandidateExperience/en/sites/{p['site']}/job/{jid}",
                    locations=[l for l in locs if l], job_id=jid,
                    posted=(j.get("PostedDate") or "")[:10],
                    description=j.get("ShortDescriptionStr", "") or "", source="oracle"))
            offset += PAGE
            if len(reqs) < PAGE:
                break
    return jobs
