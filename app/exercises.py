"""Exercise library: browse, detail, search and filter (PB-10 to PB-13) and
custom exercises (PB-41, PB-42).

A user sees the preset library (minus presets an admin removed) plus their own custom
exercises. Custom exercises are private to the user who created them.
"""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .db import execute, query_all, query_one
from .security import login_required
from .util import utcnow

bp = Blueprint("exercises", __name__, url_prefix="/exercises")

# Display order for muscle groups; any new group sorts after these.
MUSCLE_ORDER = ["Chest", "Back", "Shoulders", "Biceps", "Triceps", "Quadriceps",
                "Hamstrings", "Glutes", "Calves", "Core", "Full Body"]
EQUIPMENT = ["Barbell", "Dumbbell", "Kettlebell", "Cable", "Machine", "Bodyweight",
             "Resistance Band", "Other"]
NAME_MAX = 100
INSTRUCTIONS_MAX = 1000


def _muscle_key(name):
    return (MUSCLE_ORDER.index(name) if name in MUSCLE_ORDER else len(MUSCLE_ORDER), name)


def visible_sql(alias=""):
    """WHERE fragment for exercises a user may see; needs the user id as its one parameter."""
    a = f"{alias}." if alias else ""
    return f"(({a}created_by IS NULL AND {a}archived_at IS NULL) OR {a}created_by = ?)"


def get_visible(exercise_id, user_id):
    """An exercise the user can see and use (preset or their own custom), or None."""
    if not exercise_id:
        return None
    return query_one(
        f"SELECT id, name, muscle_group, equipment, instructions, created_by FROM exercises "
        f"WHERE id = ? AND {visible_sql()}", (exercise_id, user_id))


def search_exercises(user_id, q="", muscle="", equipment=""):
    sql = (f"SELECT id, name, muscle_group, equipment, created_by FROM exercises "
           f"WHERE {visible_sql()}")
    params = [user_id]
    if q:
        sql += " AND LOWER(name) LIKE ?"
        params.append(f"%{q.lower()}%")
    if muscle:
        sql += " AND muscle_group = ?"
        params.append(muscle)
    if equipment:
        sql += " AND equipment = ?"
        params.append(equipment)
    sql += " ORDER BY LOWER(name), id"
    return query_all(sql, tuple(params))


def group_by_muscle(rows):
    groups = {}
    for row in rows:
        groups.setdefault(row["muscle_group"], []).append(row)
    return [(m, groups[m]) for m in sorted(groups, key=_muscle_key)]


def library(user_id):
    """Grouped list for exercise pickers (templates, workouts)."""
    return group_by_muscle(search_exercises(user_id))


def validate_exercise(form, existing_names=(), muscles=MUSCLE_ORDER):
    """Shared by custom exercises and the admin page. Returns (values, errors)."""
    errors = {}
    name = " ".join((form.get("name") or "").split())
    muscle = form.get("muscle_group", "")
    equipment = form.get("equipment", "")
    instructions = (form.get("instructions") or "").strip()
    if not name:
        errors["name"] = "Give the exercise a name."
    elif len(name) > NAME_MAX:
        errors["name"] = f"Keep the name to {NAME_MAX} characters or fewer."
    elif name.lower() in {n.lower() for n in existing_names}:
        errors["name"] = "An exercise with this name already exists."
    if muscle not in muscles:
        errors["muscle_group"] = "Choose a muscle group."
    if equipment not in EQUIPMENT:
        errors["equipment"] = "Choose the equipment."
    if len(instructions) > INSTRUCTIONS_MAX:
        errors["instructions"] = f"Keep instructions to {INSTRUCTIONS_MAX} characters or fewer."
    return {"name": name, "muscle_group": muscle, "equipment": equipment,
            "instructions": instructions}, errors


# ------------------------------------------------------------------ views

@bp.route("/")
@login_required
def index():
    uid = g.user["id"]
    q = request.args.get("q", "").strip()[:100]
    muscle = request.args.get("muscle", "")
    equipment = request.args.get("equipment", "")
    rows = search_exercises(uid)
    muscles = sorted({r["muscle_group"] for r in rows}, key=_muscle_key)
    equipment_list = sorted({r["equipment"] for r in rows})
    # Render the whole library and mark non-matches hidden, so live filtering
    # in the browser can reveal them again without another request.
    matches = {r["id"] for r in search_exercises(uid, q, muscle, equipment)}
    return render_template(
        "exercises/index.html", groups=group_by_muscle(rows), matches=matches,
        total=len(matches),
        q=q, muscle=muscle, equipment=equipment, muscles=muscles,
        equipment_list=equipment_list,
    )


@bp.route("/<int:exercise_id>")
@login_required
def detail(exercise_id):
    exercise = get_visible(exercise_id, g.user["id"])
    if exercise is None:
        abort(404)
    return render_template("exercises/detail.html", exercise=exercise)


@bp.route("/new", methods=("GET", "POST"))
@login_required
def create():
    """PB-41: add a custom exercise to my library (visible only to me, PB-42)."""
    uid = g.user["id"]
    form, errors = {"muscle_group": "", "equipment": ""}, {}
    if request.method == "POST":
        own = [r["name"] for r in query_all("SELECT name FROM exercises WHERE created_by = ?", (uid,))]
        form, errors = validate_exercise(request.form, own)
        if not errors:
            row = execute(
                "INSERT INTO exercises (name, muscle_group, equipment, instructions, is_preset, "
                "created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id",
                (form["name"], form["muscle_group"], form["equipment"], form["instructions"],
                 False, uid, utcnow()))
            flash(f"“{form['name']}” added to your exercise library.", "success")
            return redirect(url_for("exercises.detail", exercise_id=row["id"]))
    return render_template("exercises/form.html", form=form, errors=errors, muscles=MUSCLE_ORDER,
                           equipment=EQUIPMENT, title="Add a custom exercise",
                           action=url_for("exercises.create"),
                           cancel=url_for("exercises.index")), 400 if errors else 200
