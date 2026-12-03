"""Sending email (used by password reset, PB-27).

Pick a backend with MAIL_BACKEND:
  console  (default) - print the email to the server log; good for local development
  smtp     - send through an SMTP server (MAIL_SERVER, MAIL_PORT, MAIL_USERNAME,
             MAIL_PASSWORD, MAIL_USE_TLS)
  resend   - send through the Resend HTTP API (RESEND_API_KEY); works on hosts that
             block outgoing SMTP ports
In tests (TESTING=True) emails are kept in app.extensions["outbox"] instead.
"""
import json
import smtplib
import urllib.request
from email.message import EmailMessage

from flask import current_app


def send_email(to, subject, body):
    app = current_app
    cfg = app.config
    if app.testing:
        app.extensions.setdefault("outbox", []).append({"to": to, "subject": subject, "body": body})
        return True
    backend = cfg.get("MAIL_BACKEND", "console")
    sender = cfg.get("MAIL_FROM", "FitPlus <no-reply@fitplus.local>")
    try:
        if backend == "smtp":
            msg = EmailMessage()
            msg["From"], msg["To"], msg["Subject"] = sender, to, subject
            msg.set_content(body)
            with smtplib.SMTP(cfg["MAIL_SERVER"], int(cfg.get("MAIL_PORT", 587)), timeout=15) as s:
                if cfg.get("MAIL_USE_TLS", True):
                    s.starttls()
                if cfg.get("MAIL_USERNAME"):
                    s.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
                s.send_message(msg)
        elif backend == "resend":
            req = urllib.request.Request(
                "https://api.resend.com/emails",
                data=json.dumps({"from": sender, "to": [to], "subject": subject,
                                 "text": body}).encode(),
                headers={"Authorization": f"Bearer {cfg['RESEND_API_KEY']}",
                         "Content-Type": "application/json"},
            )
            urllib.request.urlopen(req, timeout=15).read()
        else:
            app.logger.warning("EMAIL (console backend)\nTo: %s\nSubject: %s\n\n%s", to, subject, body)
        return True
    except Exception:  # never show mail errors to the user; log them for the team
        app.logger.exception("Could not send email to %s", to)
        return False
