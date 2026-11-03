"""Numbers shared by goals, progress charts and the dashboard (Sprint 3)."""
from datetime import timedelta

from .db import query_all, query_one
from .util import local_day_bounds_utc, local_today, to_local


def week_start(day):
    """Monday of the week containing `day`."""
    return day - timedelta(days=day.weekday())


def this_week_days():
    start = week_start(local_today())
    return [start + timedelta(days=i) for i in range(7)]


def workouts_this_week(user_id):
    """Finished workouts this local week (Mon–Sun), oldest first."""
    days = this_week_days()
    start, end = local_day_bounds_utc(days[0], days[-1])
    return query_all(
        "SELECT id, name, started_at FROM workout_sessions WHERE user_id = ? "
        "AND finished_at IS NOT NULL AND started_at >= ? AND started_at < ? "
        "ORDER BY started_at, id", (user_id, start, end))


def current_body_weight(user_id):
    """Latest body weight entry in kg, or the profile weight if nothing is logged."""
    row = query_one("SELECT weight_kg FROM body_weights WHERE user_id = ? "
                    "ORDER BY entry_date DESC LIMIT 1", (user_id,))
    if row:
        return row["weight_kg"]
    row = query_one("SELECT weight_kg FROM profiles WHERE user_id = ?", (user_id,))
    return row["weight_kg"] if row else None


def best_lift(user_id, exercise_id):
    """Heaviest weight (kg) the user has logged for an exercise, or 0."""
    row = query_one(
        "SELECT MAX(ss.weight_kg) AS best FROM session_sets ss "
        "JOIN session_exercises se ON se.id = ss.session_exercise_id "
        "JOIN workout_sessions s ON s.id = se.session_id "
        "WHERE s.user_id = ? AND se.exercise_id = ?", (user_id, exercise_id))
    return row["best"] or 0


def logged_exercises(user_id):
    """Exercises the user has at least one set for, most recently trained first."""
    return query_all(
        "SELECT e.id, e.name, MAX(s.started_at) AS last_at FROM session_sets ss "
        "JOIN session_exercises se ON se.id = ss.session_exercise_id "
        "JOIN workout_sessions s ON s.id = se.session_id "
        "JOIN exercises e ON e.id = se.exercise_id "
        "WHERE s.user_id = ? AND s.finished_at IS NOT NULL "
        "GROUP BY e.id, e.name ORDER BY MAX(s.started_at) DESC, e.name", (user_id,))


def local_date(dt_utc):
    return to_local(dt_utc).date()
