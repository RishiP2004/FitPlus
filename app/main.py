"""Starter/home page, health check and dashboard (PB-03, PB-06, PB-20, PB-35 to PB-37)."""
from flask import Blueprint, g, jsonify, redirect, render_template, url_for

from .db import query_one
from .profile import get_profile, to_display
from .cardio import distance_unit, fmt_distance, week_totals
from .exercises import visible_sql
from .goals import user_goals
from .planner import upcoming
from .security import login_required
from .stats import local_date, this_week_days, workouts_this_week
from .util import local_today, weight_unit

bp = Blueprint("main", __name__)


@bp.route("/")
def index():
    if g.user:
        if g.active_workout:  # PB-20: reopening the app returns to the unfinished workout
            return redirect(url_for("workouts.view", session_id=g.active_workout["id"]))
        return redirect(url_for("main.dashboard"))
    return render_template("index.html")


@bp.route("/health")
def health():
    try:
        count = query_one("SELECT COUNT(*) AS n FROM exercises")["n"]
        return jsonify(status="ok", database="ok", preset_exercises=count)
    except Exception as exc:  # report, don't crash, so the host can see it
        return jsonify(status="error", database="unreachable", detail=type(exc).__name__), 503


@bp.route("/dashboard")
@login_required
def dashboard():
    profile = get_profile(g.user["id"])
    shown = to_display(profile) if profile else None
    exercise_count = query_one(
        f"SELECT COUNT(*) AS n FROM exercises WHERE {visible_sql()}", (g.user["id"],)
    )["n"]
    uid = g.user["id"]
    stats = {
        "templates": query_one("SELECT COUNT(*) AS n FROM workout_templates WHERE user_id = ?",
                               (uid,))["n"],
        "workouts": query_one("SELECT COUNT(*) AS n FROM workout_sessions WHERE user_id = ? "
                              "AND finished_at IS NOT NULL", (uid,))["n"],
        "last": query_one("SELECT id, name, started_at FROM workout_sessions WHERE user_id = ? "
                          "AND finished_at IS NOT NULL ORDER BY started_at DESC, id DESC", (uid,)),
    }
    # PB-35: workouts this week (Mon–Sun, local time)
    week = workouts_this_week(uid)
    cardio = week_totals(uid)  # PB-40: cardio counts in the weekly totals
    cardio["distance"] = fmt_distance(cardio["distance_km"], distance_unit(uid)) or "0"
    cardio["unit"] = distance_unit(uid)
    done_days = {local_date(w["started_at"]) for w in week} | cardio["days"]
    days = [{"date": d, "label": f"{d:%a}"[:2], "done": d in done_days, "today": d == local_today()}
            for d in this_week_days()]
    # PB-36: goal progress
    goals = user_goals(uid, weight_unit(uid))
    weekly_goal = next((gl for gl in goals if gl["goal_type"] == "workouts_per_week"), None)
    # PB-37: next scheduled workout (today or later) and last workout
    upcoming_items = upcoming(uid, limit=1)
    return render_template(
        "dashboard.html", profile=profile, shown=shown, exercise_count=exercise_count,
        stats=stats, week=week, cardio=cardio, days=days, goals=goals, weekly_goal=weekly_goal,
        next_workout=upcoming_items[0] if upcoming_items else None, today=local_today(),
    )
