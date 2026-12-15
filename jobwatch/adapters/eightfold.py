"""Eightfold-powered career sites (Netflix, Microsoft, Qualcomm, Micron, ...).

params: host = "explore.jobs.netflix.net", domain = "netflix.com"
"""
from ..http import get_json
from ..models import Company, Job

QUERIES = ["software engineer", "site reliability", "devops", "platform", "infrastructure", "backend"]
PAGE = 10
MAX_PAGES = 8


def fetch(c: Company) -> list[Job]:
    p = c.params
    seen, jobs = set(), []
    for q in p.get("queries", QUERIES):
        for page in range(MAX_PAGES):
            url = (f"https://{p['host']}/api/apply/v2/jobs?domain={p['domain']}"
                   f"&location=India&query={q.replace(' ', '%20')}&start={page*PAGE}&num={PAGE}")
            data = get_json(url)
            pos = data.get("positions", []) or []
            for j in pos:
                jid = str(j.get("id", ""))
                if jid in seen:
                    continue
                seen.add(jid)
                locs = list(j.get("locations") or []) or [j.get("location", "")]
                jobs.append(Job(
                    company=c.name, title=j.get("name", ""),
                    url=j.get("canonicalPositionUrl") or f"https://{p['host']}/careers/job/{jid}",
                    locations=[l for l in locs if l], job_id=jid,
                    posted=str(j.get("t_create") or ""), source="eightfold"))
            if len(pos) < PAGE:
                break
    return jobs
