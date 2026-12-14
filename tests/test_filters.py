import unittest

from jobwatch.filters import Filters
from jobwatch.models import Job

F = Filters()


def J(title, loc="Bengaluru, India"):
    return Job(company="X", title=title, url="u", locations=[loc])


class TitleTests(unittest.TestCase):
    keep = [
        "Software Engineer II, Backend", "Senior Software Engineer - Platform",
        "SDE 2 - Infrastructure", "Senior Site Reliability Engineer", "DevOps Engineer II",
        "Sr. Backend Engineer", "Software Development Engineer II", "Senior Platform Engineer",
        "Software Engineer III", "Senior Cloud Infrastructure Engineer",
        "Lead Software Engineer", "Software Engineer, Payments",  # unlevelled kept by default
        "Senior Engineer, Distributed Systems", "MTS 2, Backend",
    ]
    drop = [
        "Software Engineer I", "SDE-1 Backend", "Junior Backend Developer", "Associate Software Engineer",
        "Senior Frontend Engineer", "Android Engineer II", "Senior QA Engineer", "SDET II",
        "Staff Software Engineer, Platform", "Principal SRE", "Engineering Manager, Platform",
        "Senior Product Manager, Platform", "Software Engineering Intern", "Senior Data Analyst",
        "Senior Solutions Engineer", "Senior Data Scientist", "Senior ASIC Verification Engineer",
        "Senior Data Engineer", "Recruiter, Engineering",
    ]

    def test_keep(self):
        for t in self.keep:
            with self.subTest(t=t):
                self.assertTrue(F.title_ok(t), t)

    def test_drop(self):
        for t in self.drop:
            with self.subTest(t=t):
                self.assertFalse(F.title_ok(t), t)

    def test_options(self):
        self.assertFalse(Filters({"allow_unlevelled": False}).title_ok("Software Engineer, Payments"))
        self.assertTrue(Filters({"allow_staff": True}).title_ok("Staff Software Engineer, Platform"))
        self.assertFalse(Filters({"require_role_word": True}).title_ok("Senior Software Engineer"))
        self.assertTrue(Filters({"require_role_word": True}).title_ok("Senior Backend Engineer"))


class LocationTests(unittest.TestCase):
    def test_india(self):
        for loc in ["Bangalore", "Hyderabad, Telangana, India", "Remote - India", "Gurugram",
                    "Pune, MH, IN", "IND-Noida", "New Delhi", "Chennai"]:
            with self.subTest(loc=loc):
                self.assertTrue(F.location_ok(J("x", loc)), loc)

    def test_not_india(self):
        for loc in ["Remote", "Indianapolis, IN, USA", "Indianapolis, IN", "Carmel, IN", "Singapore", "London, UK", "San Francisco, CA"]:
            with self.subTest(loc=loc):
                self.assertFalse(F.location_ok(J("x", loc)), loc)


if __name__ == "__main__":
    unittest.main()
