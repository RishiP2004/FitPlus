"""PB-27 request reset email, PB-28 set new password from the link."""
import re
from datetime import timedelta

from app.db import execute, query_all
from tests.base import AppTestCase


class PasswordResetTests(AppTestCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.logout()

    def outbox(self):
        return self.app.extensions.get("outbox", [])

    def request_reset(self, email="ana@example.com"):
        return self.post("/forgot-password", {"email": email})

    def link_token(self):
        body = self.outbox()[-1]["body"]
        return re.search(r"/reset-password/([\w-]+)", body).group(1)

    # PB-27
    def test_reset_link_emailed(self):
        r = self.request_reset()
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Check your email", r.data)
        self.assertEqual(len(self.outbox()), 1)
        mail = self.outbox()[0]
        self.assertEqual(mail["to"], "ana@example.com")
        self.assertIn("expires in 1 hour", mail["body"])
        self.assertIn("http://localhost/reset-password/", mail["body"])

    def test_login_page_links_to_reset(self):
        self.assertIn(b"/forgot-password", self.client.get("/login").data)

    def test_unknown_email_same_message_no_email(self):
        r = self.request_reset("nobody@example.com")
        self.assertIn(b"Check your email", r.data)
        self.assertEqual(self.outbox(), [])

    def test_token_stored_hashed(self):
        self.request_reset()
        token = self.link_token()
        row = query_all("SELECT * FROM password_resets")[0]
        self.assertNotEqual(row["token_hash"], token)
        self.assertEqual(len(row["token_hash"]), 64)

    def test_link_expires_after_one_hour(self):
        self.request_reset()
        token = self.link_token()
        row = query_all("SELECT * FROM password_resets")[0]
        self.assertAlmostEqual((row["expires_at"] - row["created_at"]).total_seconds(), 3600, delta=1)
        execute("UPDATE password_resets SET expires_at = ?",
                (row["created_at"] - timedelta(seconds=1),))
        r = self.client.get(f"/reset-password/{token}")
        self.assertEqual(r.status_code, 400)
        self.assertIn(b"expired", r.data)

    def test_rate_limited(self):
        for _ in range(5):
            self.request_reset()
        self.assertEqual(len(self.outbox()), 3)

    # PB-28
    def test_valid_link_sets_new_password(self):
        self.request_reset()
        token = self.link_token()
        self.assertEqual(self.client.get(f"/reset-password/{token}").status_code, 200)
        r = self.post(f"/reset-password/{token}", {"password": "newpass99", "confirm": "newpass99"})
        self.assertIn("/login", r.headers["Location"])
        self.assertEqual(self.login(password="newpass99").status_code, 302)

    def test_old_password_stops_working(self):
        self.request_reset()
        token = self.link_token()
        self.post(f"/reset-password/{token}", {"password": "newpass99", "confirm": "newpass99"})
        self.assertEqual(self.login(password="secret123").status_code, 401)

    def test_link_works_once(self):
        self.request_reset()
        token = self.link_token()
        self.post(f"/reset-password/{token}", {"password": "newpass99", "confirm": "newpass99"})
        self.assertEqual(self.client.get(f"/reset-password/{token}").status_code, 400)

    def test_new_password_validated(self):
        self.request_reset()
        token = self.link_token()
        r = self.post(f"/reset-password/{token}", {"password": "short", "confirm": "short"})
        self.assertEqual(r.status_code, 400)
        r = self.post(f"/reset-password/{token}", {"password": "newpass99", "confirm": "other999"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.login().status_code, 302)  # old password still works

    def test_bad_token_rejected(self):
        self.assertEqual(self.client.get("/reset-password/not-a-real-token").status_code, 400)
