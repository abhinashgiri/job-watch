"""Check candidate job-board endpoints and print status, size and a short sample.

Used to find the right feed for companies the probe can't read. Prints only
public job-board data (status codes, counts, first job titles).
"""
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
WD_BODY = {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": "software engineer"}


def wd(host, tenant, site):
    return ("POST", f"https://{host}/wday/cxs/{tenant}/{site}/jobs", WD_BODY)


def ora(host, site):
    f = f'findReqs;siteNumber={site},facetsList=NONE,limit=5,keyword="software",location="India"'
    return ("GET", f"https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitions"
                   f"?onlyData=true&finder={urllib.request.quote(f, safe='=;,')}", None)


def ef(host, domain):
    return ("GET", f"https://{host}/api/apply/v2/jobs?domain={domain}&location=India&query=software&num=5", None)


C = {
    "wd walmart504": wd("walmart.wd504.myworkdayjobs.com", "walmart", "WalmartExternal"),
    "wd walmart5": wd("walmart.wd5.myworkdayjobs.com", "walmart", "WalmartExternal"),
    "wd dell": wd("dell.wd1.myworkdayjobs.com", "dell", "External"),
    "wd autodesk": wd("autodesk.wd1.myworkdayjobs.com", "autodesk", "Ext"),
    "wd bofa-continuum": wd("ghr.wd1.myworkdayjobs.com", "ghr", "lateral-ba_continuum"),
    "wd bofa-lateral": wd("ghr.wd1.myworkdayjobs.com", "ghr", "Lateral-US"),
    "wd mcafee": wd("mcafee.wd1.myworkdayjobs.com", "mcafee", "External"),
    "wd qualcomm12": wd("qualcomm.wd12.myworkdayjobs.com", "qualcomm", "External"),
    "wd qualcomm5": wd("qualcomm.wd5.myworkdayjobs.com", "qualcomm", "External"),
    "wd micron": wd("micron.wd1.myworkdayjobs.com", "micron", "External"),
    "wd zendesk": wd("zendesk.wd1.myworkdayjobs.com", "zendesk", "zendesk"),
    "wd browserstack": wd("browserstack.wd3.myworkdayjobs.com", "browserstack", "External"),
    "wd sprinklr": wd("sprinklr.wd1.myworkdayjobs.com", "sprinklr", "careers"),
    "wd amd": wd("amd.wd1.myworkdayjobs.com", "amd", "External"),
    "wd docusign": wd("docusign.wd1.myworkdayjobs.com", "docusign", "DocuSign_Careers"),
    "wd arm": wd("arm.wd1.myworkdayjobs.com", "arm", "Careers"),
    "wd amdocs": wd("amdocs.wd3.myworkdayjobs.com", "amdocs", "Amdocs"),
    "wd intuit": wd("intuit.wd1.myworkdayjobs.com", "intuit", "Intuit"),
    "wd netapp": wd("netapp.wd1.myworkdayjobs.com", "netapp", "NetApp"),
    "wd nutanix": wd("nutanix.wd1.myworkdayjobs.com", "nutanix", "Nutanix"),
    "wd fortinet": wd("fortinet.wd1.myworkdayjobs.com", "fortinet", "Fortinet"),
    "wd visa": wd("visa.wd5.myworkdayjobs.com", "visa", "Visa"),
    "ef amdocs-jobs": ef("jobs.amdocs.com", "amdocs.com"),
    "ef amdocs": ef("amdocs.eightfold.ai", "amdocs.com"),
    "ef morganstanley": ef("morganstanley.eightfold.ai", "morganstanley.com"),
    "ef aexp": ef("aexp.eightfold.ai", "aexp.com"),
    "ef microsoft": ef("apply.careers.microsoft.com", "microsoft.com"),
    "ef msft-pcsx": ("GET", "https://apply.careers.microsoft.com/api/pcsx/search?domain=microsoft.com&query=software&location=India&start=0", None),
    "ms gcs": ("GET", "https://gcsservices.careers.microsoft.com/search/api/v1/search?lc=India&q=software&l=en_us&pg=1&pgSz=20", None),
    "ef qualcomm": ef("careers.qualcomm.com", "qualcomm.com"),
    "ef micron": ef("micron.eightfold.ai", "micron.com"),
    "ora uber": ora("iaziqy.fa.ocs.oraclecloud.com", "UberCareers"),
    "ora amex": ora("egug.fa.us2.oraclecloud.com", "CX_1"),
    "ora nokia": ora("fa-evmr-saasfaprod1.fa.ocs.oraclecloud.com", "CX_1"),
    "ora ford": ora("efds.fa.em5.oraclecloud.com", "CX_1"),
    "ora fortinet": ora("edel.fa.us2.oraclecloud.com", "CX_2001"),
    "ora akamai": ora("jobs.akamai.com", "CX_1"),
    "gh phonepe": ("GET", "https://boards-api.greenhouse.io/v1/boards/phonepe/jobs", None),
    "gh postman": ("GET", "https://boards-api.greenhouse.io/v1/boards/postman/jobs", None),
    "gh myntra": ("GET", "https://boards-api.greenhouse.io/v1/boards/myntra/jobs", None),
    "gh grammarly": ("GET", "https://boards-api.greenhouse.io/v1/boards/grammarly/jobs", None),
    "gh cohesity": ("GET", "https://boards-api.greenhouse.io/v1/boards/cohesity/jobs", None),
    "gh unity3d": ("GET", "https://boards-api.greenhouse.io/v1/boards/unity3d/jobs", None),
    "ashby confluent": ("GET", "https://api.ashbyhq.com/posting-api/job-board/confluent", None),
    "lever spotify": ("GET", "https://api.lever.co/v0/postings/spotify?mode=json", None),
    "lever eternal": ("GET", "https://api.lever.co/v0/postings/eternal?mode=json&limit=3", None),
    "sr Visa": ("GET", "https://api.smartrecruiters.com/v1/companies/Visa/postings?country=in&limit=5", None),
    "sr Wix2": ("GET", "https://api.smartrecruiters.com/v1/companies/Wix2/postings?country=in&limit=5", None),
    "sr Canva": ("GET", "https://api.smartrecruiters.com/v1/companies/Canva/postings?country=in&limit=5", None),
    "sr SWIGGY": ("GET", "https://api.smartrecruiters.com/v1/companies/SWIGGY/postings?country=in&limit=5", None),
    "sr swiggy-any": ("GET", "https://api.smartrecruiters.com/v1/companies/swiggy/postings?limit=5", None),
    "recruitee lenskart": ("GET", "https://lenskartcareers.recruitee.com/api/offers/", None),
    "jobvite nutanix": ("GET", "https://jobs.jobvite.com/nutanix/jobs", None),
    "darwinbox delhivery": ("GET", "https://delhivery.darwinbox.in/ms/candidateapi/job?page=1&limit=10", None),
    "darwinbox ather": ("GET", "https://atherenergy.darwinbox.in/ms/candidateapi/job?page=1&limit=10", None),
    "mynexthire swiggy": ("POST", "https://swiggy.mynexthire.com/employer/careers/reqlist/get",
                          {"source": "careers", "code": "", "filterByBuId": -1}),
    "icims amd": ("GET", "https://careers-amd.icims.com/jobs/search?ss=1&searchLocation=12781--&in_iframe=1", None),
    "icims docusign": ("GET", "https://hubcareers-docusign.icims.com/jobs/search?ss=1&in_iframe=1", None),
    "google v3": ("GET", "https://careers.google.com/api/v3/search/?location=India&q=software", None),
    "apple search": ("POST", "https://jobs.apple.com/api/role/search",
                     {"query": "software", "filters": {"postingpostLocation": ["postLocation-INDC"]}, "page": 1, "locale": "en-in"}),
    "gem promptql": ("GET", "https://api.gem.com/job_board/v0/promptql/job_posts/", None),
    "gheu phonepe": ("GET", "https://boards-api.eu.greenhouse.io/v1/boards/phonepe/jobs", None),
    "gheu postman": ("GET", "https://boards-api.eu.greenhouse.io/v1/boards/postman/jobs", None),
    "gheu myntra": ("GET", "https://boards-api.eu.greenhouse.io/v1/boards/myntra/jobs", None),
    "gheu grammarly": ("GET", "https://boards-api.eu.greenhouse.io/v1/boards/grammarly/jobs", None),
    "gheu cohesity": ("GET", "https://boards-api.eu.greenhouse.io/v1/boards/cohesity/jobs", None),
    "gheu unity3d": ("GET", "https://boards-api.eu.greenhouse.io/v1/boards/unity3d/jobs", None),
    "ghpage phonepe": ("GET", "https://job-boards.greenhouse.io/phonepe", None),
    "ghpage postman": ("GET", "https://job-boards.greenhouse.io/postman", None),
    "wd qualcomm12-empty": ("POST", "https://qualcomm.wd12.myworkdayjobs.com/wday/cxs/qualcomm/External/jobs",
                            {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": ""}),
    "wd mcafee-empty": ("POST", "https://mcafee.wd1.myworkdayjobs.com/wday/cxs/mcafee/External/jobs",
                        {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": ""}),
    "wd autodesk-india": ("POST", "https://autodesk.wd1.myworkdayjobs.com/wday/cxs/autodesk/Ext/jobs",
                          {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": "India"}),
    "gem promptql-1": ("GET", "https://api.gem.com/job_board/v0/promptql/job_posts/", None),
}


def hit(item):
    name, (method, url, body) = item
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "User-Agent": UA, "Accept": "application/json, text/html;q=0.8",
        "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            raw = r.read()
            status = r.status
    except urllib.error.HTTPError as e:
        raw, status = e.read()[:2000], e.code
    except Exception as e:
        return f"{name:22} ERR {type(e).__name__}: {str(e)[:120]}"
    txt = raw.decode("utf-8", "replace")
    summary = ""
    try:
        j = json.loads(txt)
        if isinstance(j, dict):
            for k in ("total", "count", "totalCount", "jobs", "jobPostings", "positions", "content",
                      "items", "offers", "results", "searchResults", "totalRecords"):
                if k in j:
                    v = j[k]
                    summary += f" {k}={len(v) if isinstance(v, list) else v}"
            summary += " keys=" + ",".join(list(j)[:8])
        elif isinstance(j, list):
            summary = f" list={len(j)}"
            if j and isinstance(j[0], dict):
                summary += " keys0=" + ",".join(list(j[0])[:14])
                summary += " first=" + str(j[0].get("text") or j[0].get("title") or "")[:60]
    except ValueError:
        summary = " html:" + " ".join(txt[:200].split())[:120]
    return f"{name:22} {status} {len(raw)}B{summary}"


if __name__ == "__main__":
    import time
    only = set(sys.argv[1:])
    items = [i for i in C.items() if not only or i[0] in only]
    # one request at a time: Workday rate-limits bursts from one address
    for item in items:
        print(hit(item), flush=True)
        if item[0] == "gem promptql-1":
            pass
        time.sleep(1.5)
