"""Cardio sessions (PB-39) with km/mi units and weekly totals (PB-40).

Distances are stored in km and shown in the user's unit (km for metric profiles, mi for
imperial), which they can also pick on the form. Cardio sessions count toward the
"this week" totals on the dashboard and the workouts-per-week goal.
"""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .db import execute, query_all, query_one
from .security import login_required
from .stats import this_week_days
from .util import local_today, parse_date, parse_float, parse_int, utcnow

bp = Blueprint("cardio", __name__, url_prefix="/cardio")

KM_PER_MI = 1.609344
ACTIVITIES = ["Running", "Cycling", "Walking", "Rowing", "Swimming", "Elliptical", "Hiking",
              "Other"]


def distance_unit(user_id):
    row = query_one("SELECT unit_system FROM profiles WHERE user_id = ?", (user_id,))
    return "mi" if row and row["unit_system"] == "imperial" else "km"


def km_to(value_km, unit):
    if value_km is None:
        return None
    return value_km / KM_PER_MI if unit == "mi" else value_km


def fmt_distance(value_km, unit):
    v = km_to(value_km, unit)
    return "" if v is None else f"{v:,.2f}".rstrip("0").rstrip(".")


def cardio_sessions(user_id, day_from=None, day_to=None):
    sql = "SELECT * FROM cardio_sessions WHERE user_id = ?"
    params = [user_id]
    if day_from:
        sql += " AND performed_on >= ?"
        params.append(day_from)
    if day_to:
        sql += " AND performed_on <= ?"
        params.append(day_to)
    return query_all(sql + " ORDER BY performed_on DESC, id DESC", tuple(params))


def week_totals(user_id):
    """PB-40: this week's cardio (Mon–Sun) — sessions, minutes, distance (km), calories."""
    days = this_week_days()
    rows = cardio_sessions(user_id, days[0], days[-1])
    return {
        "sessions": rows,
        "count": len(rows),
        "minutes": sum(r["duration_minutes"] for r in rows),
        "distance_km": sum(r["distance_km"] or 0 for r in rows),
        "calories": sum(r["calories"] or 0 for r in rows),
        "days": {r["performed_on"] for r in rows},
    }


def _parse(form, default_unit):
    errors = {}
    activity = form.get("activity", "")
    if activity not in ACTIVITIES:
        errors["activity"] = "Choose an activity."
    day = parse_date(form.get("performed_on"))
    if day is None:
        errors["performed_on"] = "Enter a valid date."
    elif day > local_today():
        errors["performed_on"] = "The date can't be in the future."
    minutes = parse_float(form.get("duration_minutes"), 1, 1440)
    if minutes is None:
        errors["duration_minutes"] = "Enter the duration in minutes (1 to 1440)."
    unit = form.get("distance_unit") if form.get("distance_unit") in ("km", "mi") else default_unit
    distance_km = None
    if (form.get("distance") or "").strip():
        distance = parse_float(form.get("distance"), 0.01, 1000)
        if distance is None:
            errors["distance"] = f"Enter a distance from 0.01 to 1000 {unit}, or leave it empty."
        else:
            distance_km = round(distance * KM_PER_MI if unit == "mi" else distance, 3)
    calories = None
    if (form.get("calories") or "").strip():
        calories = parse_int(form.get("calories"), 1, 20000)
        if calories is None:
            errors["calories"] = "Enter calories as a whole number, or leave it empty."
    return (activity, day, minutes, distance_km, calories), errors


@bp.route("/", methods=("GET", "POST"))
@login_required
def index():
    uid = g.user["id"]
    unit = distance_unit(uid)
    errors, form = {}, {"activity": "Running", "performed_on": local_today().isoformat(),
                         "distance_unit": unit}
    if request.method == "POST":
        values, errors = _parse(request.form, unit)
        form = dict(request.form)
        if not errors:
            execute("INSERT INTO cardio_sessions (user_id, activity, performed_on, duration_minutes, "
                    "distance_km, calories, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (uid, *values, utcnow()))
            flash(f"{values[0]} saved.", "success")
            return redirect(url_for("cardio.index"))
    sessions = cardio_sessions(uid)
    for s in sessions:
        s["distance"] = fmt_distance(s["distance_km"], unit)
    totals = week_totals(uid)
    totals["distance"] = fmt_distance(totals["distance_km"], unit) or "0"
    return render_template("cardio/index.html", sessions=sessions, unit=unit, errors=errors,
                           form=form, activities=ACTIVITIES, totals=totals,
                           today=local_today().isoformat()), 400 if errors else 200


@bp.route("/<int:session_id>/delete", methods=("GET", "POST"))
@login_required
def delete(session_id):
    row = query_one("SELECT * FROM cardio_sessions WHERE id = ? AND user_id = ?",
                    (session_id, g.user["id"]))
    if row is None:
        abort(404)
    if request.method == "POST":
        execute("DELETE FROM cardio_sessions WHERE id = ?", (session_id,))
        flash("Cardio session deleted.", "success")
        return redirect(url_for("cardio.index"))
    d = row["performed_on"]
    return render_template("confirm.html", title="Delete cardio session",
                           message=f"Delete the {row['activity'].lower()} session on {d:%b} {d.day}, {d.year}?",
                           button="Delete session",
                           action=url_for("cardio.delete", session_id=session_id),
                           cancel=url_for("cardio.index"))
