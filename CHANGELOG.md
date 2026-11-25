# Changelog

## v1.0.0 — Final release (Nov 30, 2026)

All 50 product backlog items (PB-01 to PB-50, 88 story points) are complete.

### Finalization (Nov 23–30)
- **Fixed:** a workout left open for days showed a huge elapsed time (e.g. "655:48:41") and
  finishing it recorded a multi-week duration. Sets now record when they were logged; an
  unfinished workout older than 6 hours shows a warning, and finishing it ends it at the last
  logged set. Elapsed time over 24 h shows as "open for N days N h".
- **Fixed:** "Start rest now" was hard to see in dark mode.
- Migration `005_set_times` adds `session_sets.logged_at`.
- 6 regression tests added (184 automated tests in total).

### Sprint 4 (Nov 9–20) — R2 Feature complete
Cardio logging (km/mi, weekly totals), private custom exercises, weekly calendar with repeats
and automatic "done" marking, admin management of preset exercises, account deletion, rest timer.

### Sprint 3 (Oct 26 – Nov 6)
Password reset by email, goals with live progress, progress charts with a time range selector,
new dashboard (this week, goals, next and last workout), last performance while logging.

### Sprint 2 (Oct 12–23) — R1 MVP
Workout templates, workout logging that survives refresh, history with date filter, editing and
deleting sessions, notes, body weight log.

### Sprint 1 (Sep 28 – Oct 9)
Repository, CI, hosting and database; registration, login and logout with bcrypt; fitness
profile with kg/lb; 58-exercise library with browse, detail, search and filter.
