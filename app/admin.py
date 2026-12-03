"""Admin management of the preset exercise library (PB-46 to PB-48).

Only users with is_admin can open these pages; everyone else gets 403. Make someone an
admin from the command line:  flask --app wsgi make-admin someone@example.com

Removing a preset hides it from the library and pickers (archived_at is set) but keeps it
in existing templates and workout history, so nobody loses their logged data.
"""
from functools import wraps

import click
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .db import execute, query_all, query_one
from .exercises import EQUIPMENT, MUSCLE_ORDER, _muscle_key, validate_exercise
from .security import login_required
from .util import utcnow

bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not g.user["is_admin"]:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def _preset(exercise_id):
    row = query_one("SELECT * FROM exercises WHERE id = ? AND created_by IS NULL "
                    "AND archived_at IS NULL", (exercise_id,))
    if row is None:
        abort(404)
    return row


def _other_preset_names(exclude_id=None):
    rows = query_all("SELECT id, name FROM exercises WHERE created_by IS NULL AND archived_at IS NULL")
    return [r["name"] for r in rows if r["id"] != exclude_id]


def _validate(form, exclude_id=None):
    values, errors = validate_exercise(form, _other_preset_names(exclude_id))
    if not values["instructions"]:
        errors["instructions"] = "Preset exercises need instructions."
    return values, errors


@bp.route("/exercises")
@admin_required
def exercises():
    q = request.args.get("q", "").strip()[:100]
    sql = ("SELECT e.id, e.name, e.muscle_group, e.equipment, "
           "(SELECT COUNT(*) FROM session_exercises se WHERE se.exercise_id = e.id) AS times_logged "
           "FROM exercises e WHERE e.created_by IS NULL AND e.archived_at IS NULL")
    params = []
    if q:
        sql += " AND LOWER(e.name) LIKE ?"
        params.append(f"%{q.lower()}%")
    rows = query_all(sql + " ORDER BY LOWER(e.name)", tuple(params))
    rows.sort(key=lambda r: (_muscle_key(r["muscle_group"]), r["name"].lower()))
    return render_template("admin/exercises.html", rows=rows, q=q)


@bp.route("/exercises/new", methods=("GET", "POST"))
@admin_required
def add_exercise():
    form, errors = {"muscle_group": "", "equipment": ""}, {}
    if request.method == "POST":
        form, errors = _validate(request.form)
        if not errors:
            archived = query_one("SELECT id FROM exercises WHERE created_by IS NULL AND "
                                 "archived_at IS NOT NULL AND LOWER(name) = ?", (form["name"].lower(),))
            if archived:  # bring a removed preset back instead of clashing with its name
                execute("UPDATE exercises SET name = ?, muscle_group = ?, equipment = ?, "
                        "instructions = ?, archived_at = NULL WHERE id = ?",
                        (form["name"], form["muscle_group"], form["equipment"],
                         form["instructions"], archived["id"]))
            else:
                execute("INSERT INTO exercises (name, muscle_group, equipment, instructions, "
                        "is_preset, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                        (form["name"], form["muscle_group"], form["equipment"],
                         form["instructions"], True, utcnow()))
            flash(f"Added “{form['name']}” to the preset library.", "success")
            return redirect(url_for("admin.exercises"))
    return render_template("exercises/form.html", form=form, errors=errors, muscles=MUSCLE_ORDER,
                           equipment=EQUIPMENT, title="Add a preset exercise", admin=True,
                           action=url_for("admin.add_exercise"), submit="Add exercise",
                           cancel=url_for("admin.exercises")), 400 if errors else 200


@bp.route("/exercises/<int:exercise_id>/edit", methods=("GET", "POST"))
@admin_required
def edit_exercise(exercise_id):
    row = _preset(exercise_id)
    form, errors = row, {}
    if request.method == "POST":
        form, errors = _validate(request.form, exclude_id=exercise_id)
        if not errors:
            execute("UPDATE exercises SET name = ?, muscle_group = ?, equipment = ?, "
                    "instructions = ? WHERE id = ?",
                    (form["name"], form["muscle_group"], form["equipment"],
                     form["instructions"], exercise_id))
            flash(f"Saved “{form['name']}”.", "success")
            return redirect(url_for("admin.exercises"))
    return render_template("exercises/form.html", form=form, errors=errors, muscles=MUSCLE_ORDER,
                           equipment=EQUIPMENT, title=f"Edit {row['name']}", admin=True,
                           action=url_for("admin.edit_exercise", exercise_id=exercise_id),
                           submit="Save changes",
                           cancel=url_for("admin.exercises")), 400 if errors else 200


@bp.route("/exercises/<int:exercise_id>/remove", methods=("GET", "POST"))
@admin_required
def remove_exercise(exercise_id):
    row = _preset(exercise_id)
    if request.method == "POST":
        execute("UPDATE exercises SET archived_at = ? WHERE id = ?", (utcnow(), exercise_id))
        flash(f"Removed “{row['name']}” from the library.", "success")
        return redirect(url_for("admin.exercises"))
    return render_template(
        "confirm.html", title="Remove exercise",
        message=f"Remove “{row['name']}” from the exercise library? Users can no longer add it, "
                "but it stays in their existing templates and workout history.",
        action=url_for("admin.remove_exercise", exercise_id=exercise_id),
        button="Remove exercise", cancel=url_for("admin.exercises"))


@click.command("make-admin")
@click.argument("email")
def make_admin_command(email):
    """Give an existing account admin rights."""
    user = query_one("SELECT id FROM users WHERE email = ?", (email.strip().lower(),))
    if user is None:
        raise click.ClickException(f"No account with email {email}")
    execute("UPDATE users SET is_admin = ? WHERE id = ?", (True, user["id"]))
    click.echo(f"{email} is now an admin.")


def init_app(app):
    app.cli.add_command(make_admin_command)
