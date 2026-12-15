import unittest

from jobwatch.experience import required_years
from jobwatch.text import strip_html


class ExperienceTests(unittest.TestCase):
    def test_cases(self):
        cases = {
            "5+ years of experience building backend services": 5,
            "3-5 yrs exp in Go": 3,
            "Experience: 4 - 8 Years": 4,
            "Minimum of 6 years of professional software development experience.": 6,
            "4+ years experience. Preferred: 8+ years of experience with Kubernetes": 4,
            "Five years of hands-on experience with distributed systems": 5,
            "We have been in business for 20 years.": None,
            "Our 401k vests over 3 years": None,
            "": None,
        }
        for text, want in cases.items():
            self.assertEqual(required_years(text), want, text)

    def test_html_list(self):
        h = ("<ul><li>2+ years with Kubernetes</li><li>7+ years of software engineering experience</li>"
             "<li>Nice to have: 10+ years experience in Go</li></ul>")
        self.assertEqual(required_years(strip_html(h)), 7)
