"""Password reset by email (PB-27, PB-28).

The link contains a random token. Only its SHA-256 hash is stored, it expires after
1 hour, and it can be used once. Asking for a reset never reveals whether an email
address has an account.
"""
import hashlib
import secrets
from datetime import timedelta

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from .auth import validate_registration
from .db import execute, query_one
from .mail import send_email
from .security import hash_password
from .util import utcnow

bp = Blueprint("password_reset", __name__)

TOKEN_LIFETIME = timedelta(hours=1)
MAX_REQUESTS_PER_HOUR = 3


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_reset(user_id):
    """Store a new token for the user and return the plain token (for the link)."""
    token = secrets.token_urlsafe(32)
    now = utcnow()
    execute("INSERT INTO password_resets (user_id, token_hash, created_at, expires_at) "
            "VALUES (?, ?, ?, ?)", (user_id, _hash(token), now, now + TOKEN_LIFETIME))
    return token


def find_valid(token):
    """The reset row for a token if it exists, is unused and has not expired."""
    if not token or len(token) > 200:
        return None
    row = query_one("SELECT * FROM password_resets WHERE token_hash = ?", (_hash(token),))
    if row is None or row["used_at"] is not None or row["expires_at"] <= utcnow():
        return None
    return row


@bp.route("/forgot-password", methods=("GET", "POST"))
def forgot():
    if g.user:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = query_one("SELECT id, email FROM users WHERE email = ?", (email,)) if email else None
        if user:
            recent = query_one(
                "SELECT COUNT(*) AS n FROM password_resets WHERE user_id = ? AND created_at > ?",
                (user["id"], utcnow() - timedelta(hours=1)))["n"]
            if recent < MAX_REQUESTS_PER_HOUR:
                token = create_reset(user["id"])
                link = url_for("password_reset.reset", token=token, _external=True)
                send_email(
                    user["email"], "Reset your FitPlus password",
                    "Someone asked to reset the password for your FitPlus account.\n\n"
                    f"Open this link to choose a new password (it expires in 1 hour):\n{link}\n\n"
                    "If this wasn't you, you can ignore this email; your password won't change.",
                )
        # Same answer whether or not the account exists.
        return render_template("auth/forgot_sent.html", email=email)
    return render_template("auth/forgot.html")


@bp.route("/reset-password/<token>", methods=("GET", "POST"))
def reset(token):
    row = find_valid(token)
    if row is None:
        return render_template("auth/reset_invalid.html"), 400
    errors = {}
    if request.method == "POST":
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        errors = {k: v for k, v in validate_registration("ok@example.com", password, confirm).items()
                  if k != "email"}
        if not errors:
            now = utcnow()
            execute("UPDATE users SET password_hash = ? WHERE id = ?",
                    (hash_password(password), row["user_id"]))
            # This link and any other open links for the user stop working.
            execute("UPDATE password_resets SET used_at = ? WHERE user_id = ? AND used_at IS NULL",
                    (now, row["user_id"]))
            flash("Password changed. Log in with your new password.", "success")
            return redirect(url_for("auth.login"))
    return render_template("auth/reset.html", token=token, errors=errors), 400 if errors else 200
