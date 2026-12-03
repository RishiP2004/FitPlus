"""Fitness & Workout Tracker — Flask application factory."""
import os
from datetime import timedelta
from pathlib import Path

from flask import Flask, g, render_template, session

from . import db, util
from .security import csrf_protect, csrf_token


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)

    database_url = os.environ.get("DATABASE_URL", "")
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        DATABASE_URL=database_url,
        DATABASE_PATH=os.environ.get(
            "DATABASE_PATH", str(Path(app.instance_path) / "fitness.sqlite3")
        ),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "0") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(days=7),
        AUTO_INIT_DB=os.environ.get("AUTO_INIT_DB", "1") == "1",
        DISPLAY_TZ=os.environ.get("DISPLAY_TZ", "America/Toronto"),
        # Email for password reset (see app/mail.py)
        MAIL_BACKEND=os.environ.get("MAIL_BACKEND", "console"),
        MAIL_FROM=os.environ.get("MAIL_FROM", "FitPlus <no-reply@fitplus.local>"),
        MAIL_SERVER=os.environ.get("MAIL_SERVER", ""),
        MAIL_PORT=int(os.environ.get("MAIL_PORT", "587")),
        MAIL_USERNAME=os.environ.get("MAIL_USERNAME", ""),
        MAIL_PASSWORD=os.environ.get("MAIL_PASSWORD", ""),
        MAIL_USE_TLS=os.environ.get("MAIL_USE_TLS", "1") == "1",
        RESEND_API_KEY=os.environ.get("RESEND_API_KEY", ""),
    )
    if test_config:
        app.config.update(test_config)

    if os.environ.get("TRUST_PROXY") == "1":
        # Behind Render's proxy: use the real scheme/host so emailed links are https://...
        from werkzeug.middleware.proxy_fix import ProxyFix

        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    if app.config["SECRET_KEY"] == "dev-only-change-me" and not app.debug and not app.testing:
        app.logger.warning("SECRET_KEY is not set. Set it in the environment before deploying.")

    db.init_app(app)
    util.init_app(app)

    from . import (admin, auth, cardio, exercises, goals, history, main, password_reset, profile,
                   progress, routines, schedule, workouts)

    app.register_blueprint(main.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(profile.bp)
    app.register_blueprint(exercises.bp)
    app.register_blueprint(routines.bp)
    app.register_blueprint(workouts.bp)
    app.register_blueprint(history.bp)
    app.register_blueprint(password_reset.bp)
    app.register_blueprint(goals.bp)
    app.register_blueprint(progress.bp)
    app.register_blueprint(cardio.bp)
    app.register_blueprint(schedule.bp)
    app.register_blueprint(admin.bp)
    admin.init_app(app)

    app.before_request(csrf_protect)
    app.before_request(auth.load_logged_in_user)
    app.before_request(workouts.load_active_workout)
    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        return resp

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    def error_page(err):
        return render_template("error.html", error=err), err.code

    if app.config["AUTO_INIT_DB"]:
        with app.app_context():
            db.init_db()

    return app
