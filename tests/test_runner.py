"""End-to-end run with fake adapters: filter, dedupe, bootstrap, alert-on-success-only."""
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

from jobwatch import runner
from jobwatch.models import Job

COMPANIES = '''
[[company]]
name = "Acme"
ats = "fake"

[[company]]
name = "Broken"
ats = "fake_broken"

[[company]]
name = "Hand"
ats = "unsupported"
careers = "https://hand.example/careers"
'''


def fake(c):
    return [Job(c.name, "Senior Backend Engineer", "https://a/1", ["Bengaluru"], "1"),
            Job(c.name, "Senior Frontend Engineer", "https://a/2", ["Bengaluru"], "2"),
            Job(c.name, "Senior Backend Engineer", "https://a/3", ["London"], "3")]


def broken(c):
    raise RuntimeError("HTTP 404")


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        shutil.copy(os.path.join(os.path.dirname(__file__), "..", "config.toml"), self.root)
        with open(os.path.join(self.root, "companies.toml"), "w") as f:
            f.write(COMPANIES)
        self.adapters = mock.patch.dict(runner.ADAPTERS, {"fake": fake, "fake_broken": broken})
        self.adapters.start()

    def tearDown(self):
        self.adapters.stop()
        shutil.rmtree(self.root)

    def test_flow(self):
        with mock.patch.object(runner.notify, "send", return_value=["ntfy"]) as send:
            rr = runner.run(self.root)
            self.assertEqual([j.url for j in rr.new], ["https://a/1"])
            self.assertTrue(rr.bootstrap)
            title, body = send.call_args[0][:2]
            self.assertIn("Job watch is live", title)
            self.assertIn("pay unlisted", body)
            report = json.load(open(os.path.join(self.root, "state", "last_run.json")))
            self.assertEqual(report["readable"], ["Acme"])
            self.assertEqual({u["company"] for u in report["unreadable"]}, {"Broken", "Hand"})
            # second run: nothing new, no alert
            rr2 = runner.run(self.root)
            self.assertEqual(rr2.new, [])
            self.assertEqual(send.call_count, 1)

    def test_failed_push_keeps_job_new(self):
        with mock.patch.object(runner.notify, "send", return_value=[]):
            runner.run(self.root)
        with mock.patch.object(runner.notify, "send", return_value=["ntfy"]) as send:
            rr = runner.run(self.root)
        self.assertEqual(len(rr.new), 1)
        send.assert_called_once()

    def test_newly_readable_company_is_recorded_quietly(self):
        with mock.patch.object(runner.notify, "send", return_value=["ntfy"]) as send:
            runner.run(self.root)                       # bootstrap: Acme alerts once
            runner.ADAPTERS["fake_broken"] = lambda c: [  # Broken gets fixed
                Job(c.name, "Senior SRE", "https://b/1", ["Pune"], "1")]
            rr = runner.run(self.root)
            self.assertEqual(rr.first_read, ["Broken"])
            self.assertEqual(rr.new, [])
            self.assertEqual(len(rr.seeded), 1)
            self.assertEqual(send.call_count, 1)        # no alert for its old openings
            runner.ADAPTERS["fake_broken"] = lambda c: [
                Job(c.name, "Senior SRE", "https://b/1", ["Pune"], "1"),
                Job(c.name, "Senior Platform Engineer", "https://b/2", ["Pune"], "2")]
            rr = runner.run(self.root)                  # a later posting does alert
            self.assertEqual([j.url for j in rr.new], ["https://b/2"])
            self.assertEqual(send.call_count, 2)

    def test_scoring(self):
        with open(os.path.join(self.root, "state_resume.txt"), "w") as f:
            f.write("Go Kafka Kubernetes AWS")
        with open(os.path.join(self.root, "config.toml"), "a") as f:
            pass
        from jobwatch.score import Scorer
        s = Scorer(os.path.join(self.root, "state_resume.txt"))
        j = Job("A", "Senior Backend Engineer", "u", ["Pune"], description="We use Go, Kafka and Java")
        score, skills = s.score(j)
        self.assertEqual(skills, ["go", "kafka"])
        self.assertEqual(score, 44)   # resume skills count as "strong" (2 of 3)

    def test_profile_scoring_and_experience_cutoff(self):
        os.makedirs(os.path.join(self.root, "state"), exist_ok=True)
        with open(os.path.join(self.root, "state", "profile.toml"), "w") as f:
            f.write('[experience]\nmax_required = 5\n[skills]\ncore = ["golang", "kubernetes"]\n'
                    'strong = ["redis"]\nfamiliar = ["django"]\n')

        def jobs(c):
            return [Job(c.name, "Senior Backend Engineer", "https://a/1", ["Bengaluru"], "1",
                        description="• 4+ years of experience • Go, Kubernetes and Redis"),
                    Job(c.name, "Senior Platform Engineer", "https://a/2", ["Pune"], "2",
                        description="• 8+ years of software engineering experience • Go"),
                    Job(c.name, "SDE 2, Backend", "https://a/3", ["Pune"], "3", description="Java, Spring")]
        runner.ADAPTERS["fake"] = jobs
        with mock.patch.object(runner.notify, "send", return_value=["ntfy"]) as send:
            rr = runner.run(self.root)
        self.assertEqual(rr.too_senior, 1)
        self.assertEqual([j.url for j in rr.new], ["https://a/1", "https://a/3"])
        top = rr.scores[rr.new[0].key]
        self.assertEqual((top["score"], top["skills"], top["years"]), (89, ["go", "kubernetes", "redis"], 4.0))
        body = send.call_args_list[0][0][1]
        self.assertIn("89% fit", body)
        self.assertIn("asks 4+ yrs", body)


if __name__ == "__main__":
    unittest.main()
