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
            self.assertIn("Acme", title)
            self.assertIn("Senior Backend Engineer", body)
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
        # one push per role, sent in reverse so the best fit lands on top
        self.assertEqual(send.call_count, 2)
        title, body = send.call_args_list[-1][0][:2]
        self.assertEqual(title, "89% Acme")
        self.assertEqual(body, "Senior Backend Engineer\nBengaluru | 4+ yrs\ngo, kubernetes, redis")

    def test_stale_postings_are_recorded_quietly(self):
        def jobs(c):
            return [Job(c.name, "Senior Backend Engineer", "https://a/1", ["Bengaluru"], "1",
                        posted="2020-01-01"),
                    Job(c.name, "SDE 2, Backend", "https://a/3", ["Pune"], "3", posted="Posted Today")]
        runner.ADAPTERS["fake"] = jobs
        with mock.patch.object(runner.notify, "send", return_value=["ntfy"]) as send:
            rr = runner.run(self.root)
        self.assertEqual([j.url for j in rr.new], ["https://a/3"])
        self.assertIn("https://a/1", [j.url for j in rr.seeded])
        self.assertEqual(send.call_count, 1)
        with mock.patch.object(runner.notify, "send", return_value=["ntfy"]) as send:
            self.assertEqual(runner.run(self.root).new, [])


    def test_daily_limit_spares_top_companies(self):
        with open(os.path.join(self.root, "config.toml"), "a") as f:
            pass
        cfg = open(os.path.join(self.root, "config.toml")).read()
        cfg = cfg.replace("per_run_limit = 20", "per_run_limit = 1")
        cfg = cfg.replace('"Nykaa",', '"Nykaa", "Acme",')
        open(os.path.join(self.root, "config.toml"), "w").write(cfg)
        with open(os.path.join(self.root, "companies.toml"), "a") as f:
            f.write('\n[[company]]\nname = "Other"\nats = "fake"\n')

        def jobs(c):
            return [Job(c.name, "Senior Backend Engineer", f"https://{c.name}/1", ["Bengaluru"], "1"),
                    Job(c.name, "SDE 2, Backend", f"https://{c.name}/2", ["Pune"], "2")]
        runner.ADAPTERS["fake"] = jobs
        with mock.patch.object(runner.notify, "send", return_value=["ntfy"]) as send:
            rr = runner.run(self.root)
        by = sorted(j.url for j in rr.new)
        self.assertEqual([u for u in by if u.startswith("https://Acme")], ["https://Acme/1", "https://Acme/2"])
        self.assertEqual(len([u for u in by if u.startswith("https://Other")]), 1)
        self.assertEqual(rr.over_limit, 1)
        self.assertTrue(any(c[0][0].startswith("* ") for c in send.call_args_list))
        # the limit is per run: the next run can send another role from other companies
        runner.ADAPTERS["fake"] = lambda c: jobs(c) + [Job(c.name, "Senior SRE", f"https://{c.name}/3", ["Pune"], "3")]
        with mock.patch.object(runner.notify, "send", return_value=["ntfy"]):
            rr2 = runner.run(self.root)
        self.assertEqual(sorted(j.url for j in rr2.new), ["https://Acme/3", "https://Other/3"])


if __name__ == "__main__":
    unittest.main()
