# Job watch

Checks about 200 companies every hour for new SDE2-level and senior **backend,
platform, infrastructure, SRE and DevOps** openings in **India**, and sends one
push notification when it finds new ones.

It finds and reports only. It never applies, fills in forms or creates accounts.
Pay is shown only when the posting lists it; otherwise the alert says "pay unlisted".

## How it works

1. `companies.toml` lists every company and which job board it uses.
2. Each run reads the boards' public JSON feeds (Greenhouse, Lever, Ashby,
   SmartRecruiters, Workable, Recruitee, Workday, Eightfold, Oracle Recruiting,
   plus Amazon, Uber and Atlassian's own feeds). Companies marked `auto` are
   matched to a board by trying likely names; the result is cached in
   `state/discovered.json`.
3. `jobwatch/filters.py` keeps India locations and target titles, and drops
   frontend, mobile, QA, data, PM, intern, junior, staff/principal and manager roles.
4. `state/seen.json` remembers every job already alerted, so nothing is sent twice.
   A job is only marked seen after the push actually went out.
5. If there are new matches, one push goes out (top 10, best match first).
   The very first run sends one "job watch is live" summary of what's open now.
6. `state/last_run.json` lists every company read, every company that couldn't
   be read and why, and all matches.

Standard library only (Python 3.11+). No packages to install.

## Set up push alerts (2 minutes)

1. Install the free **ntfy** app (Android or iOS).
2. Pick a long, random topic name, e.g. `jobs-` + 16 random letters, and
   subscribe to it in the app. Anyone who knows the name can read it, so keep it unguessable.
3. Give the tool the topic as `NTFY_TOPIC` (a GitHub secret, or an env var locally).
4. Check it: `NTFY_TOPIC=... python -m jobwatch test-notify`

Telegram works too: set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.

## Run it

```bash
python -m jobwatch probe                 # which companies can be read + match counts (no alert)
python -m jobwatch run --dry-run         # full run, print matches, change nothing
python -m jobwatch run                   # real run: alert on new matches, save state
python -m jobwatch run --only Stripe Uber
python -m unittest discover -s tests -t .
```

### Hourly on GitHub Actions (free)

`.github/workflows/jobwatch.yml` runs at :28 past every hour IST. In the repo's
Settings → Secrets and variables → Actions, add `NTFY_TOPIC` (and optionally
`RESUME_TEXT`). Run it once by hand from the Actions tab with mode `probe` to
see coverage.

Privacy on a public repo: the dedupe state (`state/`) is kept in the Actions
cache, never committed, and the run logs show only counts, not job titles or
links. Secrets (topic, resume) never appear in the repo or logs. If the cache
is ever cleared, the next run sends one fresh "job watch is live" summary.

## Fixing a company it can't read

`python -m jobwatch probe` marks each company `OK` or `--` with the reason.
Open that company's careers page in a browser and look at the URL:

| URL looks like | Set in companies.toml |
|---|---|
| `xyz.wd5.myworkdayjobs.com/...` or `myworkdaysite.com/recruiting/...` | `ats = "workday"`, `url = "<that URL>"` |
| `boards.greenhouse.io/<slug>` or `job-boards.greenhouse.io/<slug>` | `ats = "greenhouse"`, `slug = "<slug>"` |
| `jobs.lever.co/<slug>` | `ats = "lever"`, `slug = "<slug>"` |
| `jobs.ashbyhq.com/<slug>` | `ats = "ashby"`, `slug = "<slug>"` |
| `jobs.smartrecruiters.com/<slug>` | `ats = "smartrecruiters"`, `slug = "<slug>"` |
| `*.eightfold.ai` or `/careers?domain=...` | `ats = "eightfold"`, `host`, `domain` |
| `*.oraclecloud.com/hcmUI/CandidateExperience/.../sites/CX_xxx` | `ats = "oracle"`, `host`, `site` |

Companies marked `unsupported` (Google, Apple, Meta, Goldman Sachs and others
with fully custom sites) have no public feed. They appear in the report with a
careers link to check by hand.

## Tuning

`config.toml`:

- `allow_unlevelled` keep titles with no level ("Software Engineer, Payments"). Default on.
- `allow_staff` include Staff/Principal. Default off.
- `require_role_word` only titles naming backend/platform/infra/SRE/DevOps work. Default off.
- `extra_include` / `extra_exclude` your own regexes.

## Experience limit and fit score

**Experience.** Each posting's text is read for how many years it asks for
("5+ years of experience", "3-5 yrs", "Minimum of six years"). Postings asking
for more than `max_required_years` in `config.toml` (default 5) are skipped.
Lines marked preferred / nice to have don't count. Postings that don't say are
kept. Pay is never a filter; alerts say "pay unlisted" when it isn't posted.

**Fit score.** Copy `profile.example.toml`, list your skills as core, strong or
familiar, and paste the whole file into a GitHub Actions secret named
`PROFILE_TOML`. It is written to `state/profile.toml` only while the run is
going and deleted before the state is saved, so it never reaches the repo,
the cache or the logs. Each alert line then shows a fit score, the matching
skills and the years asked, and alerts are sorted best fit first.

Without a profile, a plain-text resume in the `RESUME_TEXT` secret works as a
fallback (every skill found counts as strong). `min_score` in `config.toml`
drops alerts below a fit score; it is 0 (alert on all) by default.

Nothing here applies to jobs.

## Hourly runs

GitHub's cron schedule did not fire for this repo, so hourly runs keep
themselves going: a run started by hand with mode `run` checks the boards,
then waits for the next :43 past the hour IST and starts the next run. If the
chain ever stops (for example after a GitHub outage), start it again from
Actions > job-watch > Run workflow > mode `run`.

## How many alerts

Roles at the companies and groups listed in `[shortlist]` in `config.toml`
(large global companies and the Indian groups) always alert, marked with `*`.
Roles at every other company are limited to `[alerts] per_run_limit` (20)
per hourly run, best fit first; the rest are recorded quietly and not sent later.
