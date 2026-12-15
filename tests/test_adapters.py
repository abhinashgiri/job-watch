"""Parsing tests with recorded-shape sample payloads (no network)."""
import unittest
from unittest import mock

from jobwatch.adapters import (gem, amazon, ashby, atlassian, eightfold, greenhouse, lever, oracle,
                               smartrecruiters, workday)
from jobwatch.models import Company


class AdapterTests(unittest.TestCase):
    def test_greenhouse(self):
        payload = {"jobs": [{"id": 1, "title": "Senior Backend Engineer", "absolute_url": "https://x/1",
                             "location": {"name": "Bengaluru, India"}, "offices": [{"name": "India"}],
                             "updated_at": "2026-12-10T00:00:00Z", "content": "&lt;p&gt;Go, Kafka&lt;/p&gt;"}]}
        with mock.patch.object(greenhouse, "get_json", return_value=payload):
            jobs = greenhouse.fetch(Company("X", "greenhouse", params={"slug": "x"}))
        self.assertEqual(jobs[0].locations, ["Bengaluru, India", "India"])
        self.assertEqual(jobs[0].description, "Go, Kafka")

    def test_lever(self):
        payload = [{"id": "a", "text": "SDE II", "hostedUrl": "https://l/a",
                    "categories": {"location": "Pune", "allLocations": ["Pune", "Remote"]},
                    "country": "IN", "descriptionPlain": "python", "lists": []}]
        with mock.patch.object(lever, "get_json", return_value=payload):
            j = lever.fetch(Company("X", "lever", params={"slug": "x"}))[0]
        self.assertEqual(j.locations, ["Pune", "Remote", "IN"])
        self.assertEqual(j.pay, "")

    def test_ashby(self):
        payload = {"jobs": [{"id": "b", "title": "Senior SRE", "location": "Remote",
                             "secondaryLocations": [{"location": "Bangalore"}], "jobUrl": "https://a/b",
                             "compensation": {"compensationTierSummary": "₹40L – ₹60L"}}]}
        with mock.patch.object(ashby, "get_json", return_value=payload):
            j = ashby.fetch(Company("X", "ashby", params={"slug": "x"}))[0]
        self.assertIn("Bangalore", j.locations)
        self.assertEqual(j.pay, "₹40L – ₹60L")

    def test_smartrecruiters_pages(self):
        page = {"totalFound": 1, "content": [{"id": "9", "name": "Senior DevOps Engineer",
                                              "location": {"city": "Hyderabad", "country": "in"}}]}
        with mock.patch.object(smartrecruiters, "get_json", return_value=page):
            j = smartrecruiters.fetch(Company("V", "smartrecruiters", params={"slug": "Visa"}))[0]
        self.assertEqual(j.url, "https://jobs.smartrecruiters.com/Visa/9")
        self.assertIn("India", j.locations)

    def test_workday_url_parse(self):
        self.assertEqual(workday.parse_url("https://adobe.wd5.myworkdayjobs.com/en-US/external_experienced"),
                         {"host": "adobe.wd5.myworkdayjobs.com", "tenant": "adobe", "site": "external_experienced",
                          "public": "https://adobe.wd5.myworkdayjobs.com/en-US/external_experienced"})
        p = workday.parse_url("https://wd1.myworkdaysite.com/en-US/recruiting/wf/WellsFargoJobs")
        self.assertEqual((p["tenant"], p["site"]), ("wf", "WellsFargoJobs"))

    def test_workday_detail_for_multi_location(self):
        listing = {"total": 2, "jobPostings": [
            {"title": "Senior Software Engineer, Platform", "externalPath": "/job/a", "locationsText": "3 Locations",
             "bulletFields": ["R1"]},
            {"title": "Senior Frontend Engineer", "externalPath": "/job/b", "locationsText": "2 Locations",
             "bulletFields": ["R2"]}]}
        detail = {"jobPostingInfo": {"location": "Bangalore", "additionalLocations": ["Hyderabad"],
                                     "country": {"descriptor": "India"}, "jobDescription": "<b>k8s</b>"}}
        c = Company("A", "workday", params={"url": "https://a.wd5.myworkdayjobs.com/en-US/ext", "queries": ["q"]})
        with mock.patch.object(workday, "post_json", return_value=listing), \
             mock.patch.object(workday, "get_json", return_value=detail) as gj:
            jobs = workday.fetch(c)
        self.assertEqual(gj.call_count, 1)  # detail only for the title that matches
        self.assertEqual(jobs[0].locations, ["Bangalore", "Hyderabad", "India"])
        self.assertEqual(jobs[0].url, "https://a.wd5.myworkdayjobs.com/en-US/ext/job/a")

    def test_eightfold(self):
        payload = {"positions": [{"id": 7, "name": "Senior SWE", "locations": ["Hyderabad, India"],
                                  "canonicalPositionUrl": "https://m/7"}]}
        c = Company("M", "eightfold", params={"host": "h", "domain": "d", "queries": ["x"]})
        with mock.patch.object(eightfold, "get_json", return_value=payload):
            jobs = eightfold.fetch(c)
        self.assertEqual(len(jobs), 1)

    def test_oracle(self):
        payload = {"items": [{"requisitionList": [{"Id": "55", "Title": "Software Engineer III",
                                                   "PrimaryLocation": "Bengaluru, Karnataka, India",
                                                   "secondaryLocations": []}]}]}
        c = Company("J", "oracle", params={"host": "jpmc.fa.oraclecloud.com", "site": "CX_1001", "queries": ["x"]})
        with mock.patch.object(oracle, "get_json", return_value=payload):
            j = oracle.fetch(c)[0]
        self.assertTrue(j.url.endswith("/sites/CX_1001/job/55"))

    def test_amazon(self):
        payload = {"hits": 1, "jobs": [{"id_icims": "123", "title": "Software Development Engineer II",
                                        "job_path": "/en/jobs/123", "normalized_location": "Bengaluru, KA, IND"}]}
        with mock.patch.object(amazon, "get_json", return_value=payload):
            j = amazon.fetch(Company("Amazon", "amazon"))[0]
        self.assertEqual(j.url, "https://www.amazon.jobs/en/jobs/123")

    def test_gem_and_atlassian(self):
        gp = [{"id": 9, "title": "Senior Platform Engineer", "absolute_url": "https://jobs.gem.com/x/9",
               "location": {"name": "Bengaluru, India"}, "offices": [], "first_published_at": "2026-12-01T00:00:00Z"}]
        with mock.patch.object(gem, "get_json", return_value=gp):
            j = gem.fetch(Company("Hasura", "gem", params={"slug": "x"}))[0]
        self.assertEqual((j.locations, j.posted), (["Bengaluru, India"], "2026-12-01T00:00:00Z"))
        ap = [{"id": 5, "title": "Senior Backend Engineer", "locations": ["Bengaluru - India"]}]
        with mock.patch.object(atlassian, "get_json", return_value=ap):
            self.assertEqual(atlassian.fetch(Company("Atlassian", "atlassian"))[0].job_id, "5")


if __name__ == "__main__":
    unittest.main()
