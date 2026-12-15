"""Workday career sites (myworkdayjobs.com).

params: url = careers URL from the browser, or host / tenant / site, e.g.
        host = "adobe.wd5.myworkdayjobs.com", tenant = "adobe", site = "external_experienced"
Optional: queries = [...] search terms; india_facet = {facetName: [ids]} to filter server-side.
"""
import re

from ..http import FetchError, get_json, post_json


def _search(base: str, facets: dict, q: str, offset: int) -> dict:
    body = {"appliedFacets": facets, "limit": PAGE, "offset": offset, "searchText": q}
    try:
        return post_json(base + "/jobs", body)
    except FetchError as e:
        # Some tenants answer 422 to some search texts; retry once with a plainer one.
        if "HTTP 422" not in str(e):
            raise
        body["searchText"] = q.replace("India", "").strip()
        return post_json(base + "/jobs", body)
from ..models import Company, Job
from ..text import strip_html

DEFAULT_QUERIES = ["software engineer India", "backend India", "platform engineer India",
                   "site reliability India", "devops India", "infrastructure engineer India"]
PAGE = 20
MAX_PER_QUERY = 100
MULTI = re.compile(r"^\d+\s+Locations?$", re.I)


def parse_url(url: str) -> dict:
    """Turn a careers URL copied from the browser into host/tenant/site.

    https://adobe.wd5.myworkdayjobs.com/en-US/external_experienced
    https://wd1.myworkdaysite.com/en-US/recruiting/wf/WellsFargoJobs
    """
    m = re.match(r"https?://([^/]+)/(.*)", url.strip())
    if not m:
        raise ValueError(f"not a Workday URL: {url}")
    host, path = m.group(1), [x for x in m.group(2).split("/") if x]
    if path and re.fullmatch(r"[a-z]{2}-[A-Z]{2}", path[0]):
        path = path[1:]
    if path and path[0] == "recruiting":
        return {"host": host, "tenant": path[1], "site": path[2],
                "public": f"https://{host}/en-US/recruiting/{path[1]}/{path[2]}"}
    return {"host": host, "tenant": host.split(".")[0], "site": path[0],
            "public": f"https://{host}/en-US/{path[0]}"}


def fetch(c: Company) -> list[Job]:
    from ..filters import INDIA, title_matches  # local import: avoid cycle
    p = dict(c.params)
    if p.get("url"):
        p = {**parse_url(p["url"]), **p}
    base = f"https://{p['host']}/wday/cxs/{p['tenant']}/{p['site']}"
    public = p.get("public") or f"https://{p['host']}/en-US/{p['site']}"
    seen, jobs = set(), []
    for q in p.get("queries", DEFAULT_QUERIES):
        offset, total = 0, None
        while offset < MAX_PER_QUERY:
            data = _search(base, p.get("india_facet", {}), q, offset)
            if total is None:
                total = data.get("total") or 0   # Workday sends total on the first page only
            posts = data.get("jobPostings", []) or []
            for j in posts:
                path = j.get("externalPath", "")
                if not path or path in seen:
                    continue
                seen.add(path)
                title = j.get("title", "")
                locs = [j.get("locationsText", "")]
                desc, start = "", ""
                # open the posting for India roles too: the description says how many years it asks for
                if title_matches(title) and (not locs[0] or MULTI.match(locs[0]) or INDIA.search(locs[0])):
                    try:
                        d = get_json(base + path).get("jobPostingInfo", {})
                        locs = [d.get("location", "")] + list(d.get("additionalLocations") or [])
                        if d.get("country", {}).get("descriptor"):
                            locs.append(d["country"]["descriptor"])
                        desc = strip_html(d.get("jobDescription"))
                        start = d.get("startDate") or ""      # the day it was posted
                    except FetchError:
                        pass
                jobs.append(Job(company=c.name, title=title, url=public + path,
                                locations=[l for l in locs if l],
                                job_id=(j.get("bulletFields") or [path])[0],
                                posted=start or j.get("postedOn", ""), description=desc,
                                source="workday"))
            offset += PAGE
            if len(posts) < PAGE or offset >= total:
                break
    return jobs
