"""Weekly calendar (PB-43): see the week, assign templates to days, repeat weekly (PB-44)
and see which scheduled workouts are done (PB-45)."""
from datetime import timedelta

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from .planner import add_schedule, occurrences, remove_schedule
from .routines import user_templates
from .security import login_required
from .stats import week_start
from .util import local_today, parse_date, parse_int

bp = Blueprint("schedule", __name__, url_prefix="/schedule")

@bp.route("/")
@login_required
def week():
    today = local_today()
    start = week_start(parse_date(request.args.get("week")) or today)
    days = [start + timedelta(days=i) for i in range(7)]
    occ = occurrences(g.user["id"], days[0], days[-1])
    by_day = {d: [o for o in occ if o["date"] == d] for d in days}
    return render_template(
        "schedule/week.html", days=days, by_day=by_day, today=today,
        templates=user_templates(g.user["id"]),
        prev_week=(start - timedelta(days=7)).isoformat(),
        next_week=(start + timedelta(days=7)).isoformat(),
        this_week=week_start(today).isoformat(), start=start,
    )


@bp.route("/add", methods=("POST",))
@login_required
def add():
    day = parse_date(request.form.get("date"))
    error = add_schedule(g.user["id"], parse_int(request.form.get("template_id"), 1, 10**9),
                         day, request.form.get("repeat") == "1")
    flash(error or "Added to your schedule.", "error" if error else "success")
    return redirect(url_for("schedule.week", week=(day or local_today()).isoformat()))


@bp.route("/<int:item_id>/remove", methods=("POST",))
@login_required
def remove(item_id):
    from_date = parse_date(request.form.get("from_date"))
    flash(remove_schedule(g.user["id"], item_id, from_date), "success")
    return redirect(url_for("schedule.week", week=(from_date or local_today()).isoformat()))
