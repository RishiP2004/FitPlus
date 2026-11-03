"""Progress charts (PB-31 body weight, PB-32 weekly volume, PB-33 PR per exercise)
with one time range selector that applies to all charts (PB-34)."""
from datetime import timedelta

from flask import Blueprint, g, render_template, request

from .charts import bar_chart, line_chart, short_date
from .db import query_all
from .security import login_required
from .stats import local_date, logged_exercises, week_start
from .util import from_kg, local_day_bounds_utc, local_today, parse_int, weight_unit

bp = Blueprint("progress", __name__, url_prefix="/progress")

RANGES = {"4w": ("4 weeks", 28), "3m": ("3 months", 91), "all": ("All time", None)}
DEFAULT_RANGE = "3m"


def range_start(key):
    days = RANGES[key][1]
    return local_today() - timedelta(days=days - 1) if days else None


def body_weight_points(user_id, start, unit):
    sql = "SELECT entry_date, weight_kg FROM body_weights WHERE user_id = ?"
    params = [user_id]
    if start:
        sql += " AND entry_date >= ?"
        params.append(start)
    rows = query_all(sql + " ORDER BY entry_date", tuple(params))
    return [(r["entry_date"], round(from_kg(r["weight_kg"], unit), 1)) for r in rows]


def weekly_volume(user_id, start, unit):
    """(Monday, volume) for every week from the range start (or first workout) to this week."""
    begin_utc = local_day_bounds_utc(start, None)[0] if start else None
    sql = (
        "SELECT s.started_at, COALESCE(SUM(ss.reps * ss.weight_kg), 0) AS volume "
        "FROM workout_sessions s LEFT JOIN session_exercises se ON se.session_id = s.id "
        "LEFT JOIN session_sets ss ON ss.session_exercise_id = se.id "
        "WHERE s.user_id = ? AND s.finished_at IS NOT NULL"
    )
    params = [user_id]
    if begin_utc:
        sql += " AND s.started_at >= ?"
        params.append(begin_utc)
    rows = query_all(sql + " GROUP BY s.id, s.started_at ORDER BY s.started_at", tuple(params))
    if not rows:
        return []
    totals = {}
    for r in rows:
        wk = week_start(local_date(r["started_at"]))
        totals[wk] = totals.get(wk, 0) + r["volume"]
    first = max(week_start(start), min(totals)) if start else min(totals)
    last = week_start(local_today())
    weeks, wk = [], first
    while wk <= last:
        weeks.append((wk, round(from_kg(totals.get(wk, 0), unit), 1)))
        wk += timedelta(days=7)
    return weeks


def pr_points(user_id, exercise_id, start, unit):
    """Top set per workout, and the running personal record (all-time, so a PR set
    before the range still counts)."""
    rows = query_all(
        "SELECT s.started_at, MAX(ss.weight_kg) AS top FROM session_sets ss "
        "JOIN session_exercises se ON se.id = ss.session_exercise_id "
        "JOIN workout_sessions s ON s.id = se.session_id "
        "WHERE s.user_id = ? AND se.exercise_id = ? AND s.finished_at IS NOT NULL "
        "GROUP BY s.id, s.started_at ORDER BY s.started_at", (user_id, exercise_id))
    tops, prs, best, best_at = [], [], None, None
    for r in rows:
        day = local_date(r["started_at"])
        if best is None or r["top"] > best:
            best, best_at = r["top"], day
        if start is None or day >= start:
            tops.append((day, round(from_kg(r["top"], unit), 1)))
            prs.append((day, round(from_kg(best, unit), 1)))
    return tops, prs, (round(from_kg(best, unit), 1) if best is not None else None), best_at


@bp.route("/")
@login_required
def index():
    uid = g.user["id"]
    unit = weight_unit(uid)
    rng = request.args.get("range", DEFAULT_RANGE)
    if rng not in RANGES:
        rng = DEFAULT_RANGE
    start = range_start(rng)

    weights = body_weight_points(uid, start, unit)
    weight_chart = line_chart([{"points": weights, "cls": "line-a"}], unit, "bw-title",
                              f"Body weight in {unit} over {RANGES[rng][0].lower()}")

    volume = weekly_volume(uid, start, unit)
    volume_chart = bar_chart(volume, unit, "vol-title",
                             f"Total weekly training volume (reps × weight) in {unit}")

    exercises = logged_exercises(uid)
    selected = parse_int(request.args.get("exercise"), 1, 10**9)
    if selected not in {e["id"] for e in exercises}:
        selected = exercises[0]["id"] if exercises else None
    pr = {"chart": None, "tops": [], "best": None, "best_at": None, "name": None}
    if selected:
        tops, prs, best, best_at = pr_points(uid, selected, start, unit)
        pr.update(tops=tops, best=best, best_at=best_at,
                  name=next(e["name"] for e in exercises if e["id"] == selected))
        pr["chart"] = line_chart(
            [{"points": prs, "cls": "line-b", "dots": False},
             {"points": tops, "cls": "line-a"}],
            unit, "pr-title", f"Heaviest set per workout and personal record for {pr['name']}")

    return render_template(
        "progress/index.html", unit=unit, ranges=RANGES, rng=rng, weights=weights,
        weight_chart=weight_chart, volume=volume, volume_chart=volume_chart,
        exercises=exercises, selected=selected, pr=pr, short_date=short_date,
    )
