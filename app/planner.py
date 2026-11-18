"""Scheduled workouts: one-off dates and weekly repeats (PB-43 to PB-45).

A row in scheduled_workouts is either a single date or, with repeat_weekly, a series that
starts on scheduled_date and repeats every 7 days until end_date (or forever).
Occurrences are worked out on the fly. An occurrence counts as done when the user finished
a workout started from that template on that day (PB-45), so it is marked done as soon as
they log it, with nothing extra to click.
"""
from datetime import timedelta

from flask import abort

from .db import execute, query_all, query_one
from .stats import local_date
from .util import local_day_bounds_utc, local_today, utcnow

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def schedule_rows(user_id, template_id=None):
    sql = ("SELECT sw.id, sw.template_id, sw.scheduled_date, sw.repeat_weekly, sw.end_date, "
           "t.name FROM scheduled_workouts sw JOIN workout_templates t ON t.id = sw.template_id "
           "WHERE sw.user_id = ?")
    params = [user_id]
    if template_id:
        sql += " AND sw.template_id = ?"
        params.append(template_id)
    return query_all(sql + " ORDER BY sw.scheduled_date, sw.id", tuple(params))


def _dates(row, start, end):
    first = row["scheduled_date"]
    stop = min(end, row["end_date"]) if row["end_date"] else end
    if not row["repeat_weekly"]:
        if start <= first <= stop:
            yield first
        return
    d = first
    if start > first:
        d = first + timedelta(days=-(-(start - first).days // 7) * 7)
    while d <= stop:
        yield d
        d += timedelta(days=7)


def done_keys(user_id, start, end):
    """{(template_id, local date)} for finished workouts started from a template."""
    lo, hi = local_day_bounds_utc(start, end)
    rows = query_all(
        "SELECT template_id, started_at FROM workout_sessions WHERE user_id = ? "
        "AND template_id IS NOT NULL AND finished_at IS NOT NULL "
        "AND started_at >= ? AND started_at < ?", (user_id, lo, hi))
    return {(r["template_id"], local_date(r["started_at"])) for r in rows}


def occurrences(user_id, start, end, template_id=None):
    """Every scheduled workout between start and end (inclusive), oldest first."""
    done = done_keys(user_id, start, end)
    out = []
    for row in schedule_rows(user_id, template_id):
        for d in _dates(row, start, end):
            out.append({"item_id": row["id"], "date": d, "template_id": row["template_id"],
                        "name": row["name"], "repeat": bool(row["repeat_weekly"]),
                        "done": (row["template_id"], d) in done})
    out.sort(key=lambda o: (o["date"], o["name"].lower(), o["item_id"]))
    return out


def upcoming(user_id, template_id=None, limit=None, days=365):
    """Occurrences from today on that are not done yet."""
    today = local_today()
    items = [o for o in occurrences(user_id, today, today + timedelta(days=days), template_id)
             if not o["done"]]
    return items[:limit] if limit else items


def describe(row):
    d = row["scheduled_date"]
    if row["repeat_weekly"]:
        text = f"Every {WEEKDAYS[d.weekday()]} from {d:%b} {d.day}"
        if row["end_date"]:
            text += f" until {row['end_date']:%b} {row['end_date'].day}"
        return text
    return f"{d:%a %b} {d.day}, {d.year}"


def active_series(user_id, template_id=None):
    """Schedule rows that still have dates today or later, with a readable description."""
    today = local_today()
    rows = []
    for row in schedule_rows(user_id, template_id):
        last = row["end_date"] if row["repeat_weekly"] else row["scheduled_date"]
        if last is None or last >= today:
            row["text"] = describe(row)
            rows.append(row)
    return rows


DAYS_AHEAD = 365


def add_schedule(user_id, template_id, day, repeat):
    """Validate and save; returns an error message or None."""
    today = local_today()
    template = query_one("SELECT id, name FROM workout_templates WHERE id = ? AND user_id = ?",
                         (template_id, user_id)) if template_id else None
    if template is None:
        return "Choose one of your templates."
    if day is None or day < today or day > today + timedelta(days=DAYS_AHEAD):
        return "Pick a date from today up to a year ahead."
    if query_one("SELECT id FROM scheduled_workouts WHERE user_id = ? AND template_id = ? "
                 "AND scheduled_date = ?", (user_id, template_id, day)):
        return "This template is already scheduled on that date."
    execute("INSERT INTO scheduled_workouts (user_id, template_id, scheduled_date, repeat_weekly, "
            "created_at) VALUES (?, ?, ?, ?, ?)", (user_id, template_id, day, bool(repeat), utcnow()))
    return None


def remove_schedule(user_id, item_id, from_date=None):
    """Remove a one-off date, or stop a weekly series from `from_date` on."""
    row = query_one("SELECT * FROM scheduled_workouts WHERE id = ? AND user_id = ?",
                    (item_id, user_id))
    if row is None:
        abort(404)
    if row["repeat_weekly"] and from_date and from_date > row["scheduled_date"]:
        execute("UPDATE scheduled_workouts SET end_date = ? WHERE id = ?",
                (from_date - timedelta(days=1), item_id))
        return "Stopped repeating from this week."
    execute("DELETE FROM scheduled_workouts WHERE id = ?", (item_id,))
    return "Removed from your schedule."
