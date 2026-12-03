# FitPlus — Fitness & Workout Tracker

**Version 1.0.0 — final release.** All 50 backlog items are done; see [CHANGELOG.md](CHANGELOG.md).

CPS714 Group 11 project. A responsive web app to plan workouts, log sessions and track progress.

**Stack:** Python 3.10+ · Flask · SQLite (local) / PostgreSQL (hosted) · bcrypt · GitHub Actions · Render

## Sprint 1 (Sep 28 – Oct 9) — what's in this release

| ID | Story | Where |
|---|---|---|
| PB-01 | Git repo with branch protection on `main` | GitHub settings (see setup below) + PR template |
| PB-02 | CI pipeline: build + tests on every PR | `.github/workflows/ci.yml` (SQLite and PostgreSQL jobs) |
| PB-03 | Database, hosting, starter page | `app/db.py`, `app/schema/`, `render.yaml`, `/` and `/health` |
| PB-04 | Registration form with validation | `app/auth.py`, `templates/auth/register.html` |
| PB-05 | bcrypt password hashing, duplicate email check | `app/security.py`, `app/auth.py` |
| PB-06 | Login | `app/auth.py` |
| PB-07 | Logout, protected pages redirect to login | `app/auth.py`, `login_required` |
| PB-08 | Fitness profile with kg/lb units | `app/profile.py`, `templates/profile.html` |
| PB-09 | 58 preset exercises seeded | `app/seed.py` |
| PB-10 | Browse grouped by muscle group | `/exercises/` |
| PB-11 | Exercise detail with instructions | `/exercises/<id>` |
| PB-12 | Search by name (live, in-browser) | `static/exercises.js` |
| PB-13 | Filter by muscle group + equipment, combined with search | `/exercises/` |

## Sprint 2 (Oct 12 – Oct 23) — what's in this release (R1 – MVP)

| ID | Story | Where |
|---|---|---|
| PB-14 | Create and name a workout template | `/templates/`, `app/routines.py` |
| PB-15 | Add, reorder, remove exercises; target sets/reps | `/templates/<id>` |
| PB-16 | Edit (rename, change targets) and delete templates | `/templates/<id>`, confirm page |
| PB-17 | Start a workout from a template or blank | `/workouts/start`, `app/workouts.py` |
| PB-18 | Log sets, reps and weight under each exercise | `/workouts/<id>` |
| PB-19 | Finish and save a session with date and duration | Finish workout button |
| PB-20 | In-progress workout survives refresh; app returns to it | sets saved on add; `/`, login and banner resume it |
| PB-21 | Workout history, newest first; open a session for all sets | `/history`, `app/history.py` |
| PB-22 | Filter history by date range | `/history?from=…&to=…` |
| PB-23 | Edit logged sets in past sessions | Edit link on each set |
| PB-24 | Delete past sessions (with confirmation) | Delete this workout |
| PB-25 | Notes on sessions (up to 500 characters) | Notes box on the session page |
| PB-26 | Body weight: one entry per date, edit/delete, listed in history | `/body-weight` |

Weights are stored in kg and shown in the user's profile unit (kg or lb). Times are stored in UTC
and shown in `DISPLAY_TZ` (default America/Toronto). Sprint 2 tables are in `app/schema/002_*.sql`
and are applied automatically on start-up.

## Sprint 3 (Oct 26 – Nov 6) — what's in this release (R2 – Feature complete, part 1)

| ID | Story | Where |
|---|---|---|
| PB-27 | Request a password reset email; link expires after 1 hour | `/forgot-password`, `app/password_reset.py`, `app/mail.py` |
| PB-28 | Set a new password from the link; old password stops working | `/reset-password/<token>` |
| PB-29 | Create goals: target body weight, workouts per week, lift PR | `/goals/`, `app/goals.py` |
| PB-30 | Goal progress as % complete, updated from logged data | `/goals/`, dashboard |
| PB-31 | Body weight chart | `/progress/`, `app/progress.py`, `app/charts.py` |
| PB-32 | Weekly volume chart | `/progress/` |
| PB-33 | Personal record chart per exercise (exercise selectable) | `/progress/?exercise=<id>` |
| PB-34 | Time range selector (4 weeks, 3 months, all time) for all charts | `/progress/?range=4w`, `3m`, `all` |
| PB-35 | Dashboard: workouts this week | `/dashboard` |
| PB-36 | Dashboard: goal progress | `/dashboard` |
| PB-37 | Dashboard: next scheduled and last workout | `/dashboard`; schedule a template by date on its page |
| PB-38 | Show last performance while logging | "Last time" line on each exercise; add-set form prefilled |

Charts are inline SVG drawn on the server (no JavaScript library), with a "Show data" table for
screen readers. Reset tokens are stored as SHA-256 hashes, work once, and are limited to 3 requests
per hour per account. Sprint 3 tables are in `app/schema/003_*.sql`.

## Sprint 4 (Nov 9 – Nov 20) — what's in this release (R2 – Feature complete)

| ID | Story | Where |
|---|---|---|
| PB-39 | Log cardio: activity, date, duration, distance, calories | `/cardio/`, `app/cardio.py` |
| PB-40 | Cardio in km or mi; counted in weekly totals (dashboard, weekly goal, history) | `/cardio/`, `/dashboard` |
| PB-41 | Create custom exercises (name, muscle group, equipment) | `/exercises/new` |
| PB-42 | Custom exercises private to their creator and usable in templates/workouts | `app/exercises.py` (`visible_sql`) |
| PB-43 | Weekly calendar: assign templates to days | `/schedule/`, `app/schedule.py`, `app/planner.py` |
| PB-44 | Repeat scheduled workouts weekly (stop repeating from any week) | calendar and template page |
| PB-45 | Scheduled workouts marked done automatically when logged | calendar, dashboard |
| PB-46 | Admin-only exercise management (others get 403) | `/admin/exercises`, `app/admin.py` |
| PB-47 | Admin: add and edit preset exercises | `/admin/exercises/new`, `/admin/exercises/<id>/edit` |
| PB-48 | Admin: remove preset exercises (kept in existing history) | `/admin/exercises/<id>/remove` |
| PB-49 | Delete account and all personal data (password + typed confirmation) | `/profile/delete` |
| PB-50 | Rest timer between sets: starts on each set, default 90 s, adjustable, alerts | workout page, `static/workout.js` |

Make someone an admin with `flask --app wsgi make-admin someone@example.com`. Sprint 4 schema
changes are in `app/schema/004_*.sql`.

Each story's acceptance criteria are tested in `tests/` (184 tests: 36 Sprint 1, 53 Sprint 2,
42 Sprint 3, 47 Sprint 4, 6 final regression tests).

### Sending password reset emails

By default (`MAIL_BACKEND=console`) the email is written to the server log, which is enough for
local testing: copy the link from the terminal. To send real emails, set either:

- `MAIL_BACKEND=resend`, `RESEND_API_KEY=...`, `MAIL_FROM="FitPlus <you@yourdomain>"` (works on Render), or
- `MAIL_BACKEND=smtp`, `MAIL_SERVER`, `MAIL_PORT` (587), `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM`.

## Run it locally

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
flask --app wsgi run --debug         # http://127.0.0.1:5000
```

The SQLite database is created and seeded automatically in `instance/fitness.sqlite3`.
To reset it, delete that file. To migrate/seed by hand: `flask --app wsgi init-db`.

## Run the tests

```bash
pytest -q --cov=app
```

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | dev value | Signs session cookies. **Must** be set in production. |
| `DATABASE_URL` | empty (SQLite) | `postgresql://...` to use PostgreSQL |
| `DATABASE_PATH` | `instance/fitness.sqlite3` | SQLite file location |
| `SESSION_COOKIE_SECURE` | `0` | Set `1` behind HTTPS |
| `AUTO_INIT_DB` | `1` | Migrate + seed on startup |
| `DISPLAY_TZ` | `America/Toronto` | Timezone used to show times and filter history by date |
| `MAIL_BACKEND` | `console` | `console`, `smtp` or `resend` (password reset email) |
| `TRUST_PROXY` | `0` | Set `1` behind Render's proxy so emailed links use https |

## One-time setup (Sprint 1 tasks that need a person)

1. **Push the code**: `git push -u origin sprint-1`, then open a pull request into `main`.
2. **Branch protection (PB-01)**: GitHub repo → Settings → Branches → Add rule for `main`:
   tick *Require a pull request before merging* (1 approval) and *Require status checks to pass*,
   then pick **Tests (SQLite)** and **Tests (PostgreSQL)**. Add teammates under Settings → Collaborators.
3. **CI (PB-02)**: runs automatically once the workflow is on GitHub. Check the *Actions* tab.
4. **Hosting + database (PB-03)**: sign in to [render.com](https://render.com) with GitHub →
   New → Blueprint → pick this repo. Render creates the web service and PostgreSQL database from
   `render.yaml`. When it's live, open `https://<your-service>.onrender.com/health` — it should show
   `"database": "ok"`. Put that URL in the team docs as the test URL.

## Project layout

```
app/            Flask app (blueprints: main, auth, password_reset, profile, exercises, routines,
                workouts, history, goals, progress, cardio, schedule, admin)
  schema/       SQL migrations (SQLite + PostgreSQL)
  templates/    Jinja pages
  static/       CSS + JS
tests/          unittest/pytest suite, one file per area
wsgi.py         Entry point
render.yaml     Hosting blueprint
```
