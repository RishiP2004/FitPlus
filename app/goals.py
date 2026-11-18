"""Fitness goals (PB-29) and goal progress (PB-30).

Progress is worked out from the user's data every time it is shown, so it updates as
soon as they log a workout, a set or a body weight.
"""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .cardio import week_totals
from .db import execute, query_all, query_one
from .exercises import get_visible, visible_sql
from .security import login_required
from .stats import best_lift, current_body_weight, workouts_this_week
from .util import fmt_weight, parse_float, parse_int, to_kg, utcnow, weight_unit

bp = Blueprint("goals", __name__, url_prefix="/goals")

GOAL_TYPES = {
    "target_weight": "Reach a body weight",
    "workouts_per_week": "Workouts per week",
    "lift_pr": "Lift personal record",
}
MAX_GOALS = 20
RANGES = {
    "target_weight": {"kg": (20, 400), "lb": (44, 880)},
    "lift_pr": {"kg": (1, 1000), "lb": (2, 2200)},
    "workouts_per_week": (1, 14),
}


def goal_progress(goal, unit, user_id):
    """Adds title, current/target text and percent (0–100) to a goal row."""
    gtype = goal["goal_type"]
    target = goal["target_value"]
    if gtype == "target_weight":
        start = goal["start_value"]
        current = current_body_weight(user_id)
        if current is None or start is None:
            pct = 0
        elif abs(start - target) < 0.05:
            pct = 100 if abs(current - target) < 0.05 else 0
        else:
            pct = (start - current) / (start - target) * 100
        goal["title"] = f"Reach {fmt_weight(target, unit)} {unit}"
        goal["current_text"] = (f"Now {fmt_weight(current, unit)} {unit}, started at "
                                f"{fmt_weight(start, unit)} {unit}") if current is not None else "No body weight logged"
    elif gtype == "workouts_per_week":
        # PB-40: cardio sessions count toward the weekly total too
        done = len(workouts_this_week(user_id)) + week_totals(user_id)["count"]
        pct = done / target * 100
        goal["title"] = f"{int(target)} workout{'s' if target != 1 else ''} per week"
        goal["current_text"] = f"{done} of {int(target)} done this week"
    else:  # lift_pr
        best = best_lift(user_id, goal["exercise_id"])
        pct = best / target * 100 if target else 0
        goal["title"] = f"{goal.get('exercise_name') or 'Lift'}: {fmt_weight(target, unit)} {unit}"
        goal["current_text"] = f"Best so far {fmt_weight(best, unit)} {unit}"
    goal["percent"] = int(max(0, min(100, round(pct))))
    goal["achieved"] = goal["percent"] >= 100
    return goal


def user_goals(user_id, unit):
    rows = query_all(
        "SELECT g.*, e.name AS exercise_name FROM goals g "
        "LEFT JOIN exercises e ON e.id = g.exercise_id WHERE g.user_id = ? "
        "ORDER BY g.created_at, g.id", (user_id,))
    return [goal_progress(r, unit, user_id) for r in rows]


def _lift_choices(user_id):
    return query_all(f"SELECT id, name FROM exercises WHERE {visible_sql()} "
                     "AND equipment <> 'Bodyweight' ORDER BY LOWER(name)", (user_id,))


def _render(unit, errors=None, form=None, status=200):
    return render_template(
        "goals/index.html", goals=user_goals(g.user["id"], unit), unit=unit, types=GOAL_TYPES,
        exercises=_lift_choices(g.user["id"]), errors=errors or {}, form=form or {"goal_type": "target_weight"},
    ), status


@bp.route("/", methods=("GET", "POST"))
@login_required
def index():
    unit = weight_unit(g.user["id"])
    if request.method == "GET":
        return _render(unit)
    form = request.form
    gtype = form.get("goal_type")
    errors = {}
    exercise_id, start, target = None, None, None
    if gtype not in GOAL_TYPES:
        errors["goal_type"] = "Choose a goal type."
    elif gtype == "workouts_per_week":
        target = parse_int(form.get("target_workouts"), *RANGES[gtype])
        if target is None:
            errors["target_workouts"] = "Enter a whole number of workouts from 1 to 14."
    else:
        low, high = RANGES[gtype][unit]
        value = parse_float(form.get("target_weight" if gtype == "target_weight" else "target_lift"),
                            low, high)
        field = "target_weight" if gtype == "target_weight" else "target_lift"
        if value is None:
            errors[field] = f"Enter a weight between {low} and {high} {unit}."
        else:
            target = round(to_kg(value, unit), 3)
        if gtype == "target_weight":
            start = current_body_weight(g.user["id"])
            if start is None:
                errors[field] = "Log your body weight or set up your profile first, so we know where you're starting."
        else:
            exercise_id = parse_int(form.get("exercise_id"), 1, 10**9)
            if not get_visible(exercise_id, g.user["id"]):
                errors["exercise_id"] = "Choose an exercise."
            else:
                start = best_lift(g.user["id"], exercise_id)
    count = query_one("SELECT COUNT(*) AS n FROM goals WHERE user_id = ?", (g.user["id"],))["n"]
    if not errors and count >= MAX_GOALS:
        errors["goal_type"] = f"You can have up to {MAX_GOALS} goals. Delete one first."
    if errors:
        return _render(unit, errors, dict(form), 400)
    execute("INSERT INTO goals (user_id, goal_type, target_value, start_value, exercise_id, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (g.user["id"], gtype, target, start, exercise_id, utcnow()))
    flash("Goal saved.", "success")
    return redirect(url_for("goals.index"))


@bp.route("/<int:goal_id>/delete", methods=("GET", "POST"))
@login_required
def delete(goal_id):
    goal = query_one("SELECT g.*, e.name AS exercise_name FROM goals g LEFT JOIN exercises e "
                     "ON e.id = g.exercise_id WHERE g.id = ? AND g.user_id = ?",
                     (goal_id, g.user["id"]))
    if goal is None:
        abort(404)
    if request.method == "POST":
        execute("DELETE FROM goals WHERE id = ?", (goal_id,))
        flash("Goal deleted.", "success")
        return redirect(url_for("goals.index"))
    goal = goal_progress(goal, weight_unit(g.user["id"]), g.user["id"])
    return render_template("confirm.html", title="Delete goal",
                           message=f"Delete the goal “{goal['title']}”?", button="Delete goal",
                           action=url_for("goals.delete", goal_id=goal_id),
                           cancel=url_for("goals.index"))

