"""PB-49 delete account and personal data, PB-50 rest timer."""
from app.db import execute, query_all, query_one
from app.util import local_today, utcnow
from tests.sprint2 import Sprint2Case

TABLES = {  # table -> column holding the owner's user id (or a query)
    "profiles": "user_id", "workout_templates": "user_id", "workout_sessions": "user_id",
    "body_weights": "user_id", "goals": "user_id", "password_resets": "user_id",
    "scheduled_workouts": "user_id", "cardio_sessions": "user_id", "exercises": "created_by",
}


class DeleteAccountTests(Sprint2Case):
    def fill_everything(self):
        self.post("/profile/", {"unit_system": "metric", "age": "25", "weight": "80", "height": "175",
                                "fitness_level": "Beginner", "goal": "Lose weight"})
        tid = self.make_template()
        self.post(f"/templates/{tid}/schedule", {"scheduled_date": local_today().isoformat(), "repeat": "1"})
        self.finished_workout()
        self.post("/body-weight", {"entry_date": "2026-10-01", "weight": "80"})
        self.post("/goals/", {"goal_type": "workouts_per_week", "target_workouts": "3"})
        self.post("/cardio/", {"activity": "Running", "performed_on": local_today().isoformat(),
                               "duration_minutes": "20"})
        self.post("/exercises/new", {"name": "My Move", "muscle_group": "Core", "equipment": "Other"})
        execute("INSERT INTO password_resets (user_id, token_hash, created_at, expires_at) "
                "VALUES (?, ?, ?, ?)", (self.uid, "x" * 64, utcnow(), utcnow()))

    def counts(self, uid):
        return {t: query_one(f"SELECT COUNT(*) AS n FROM {t} WHERE {c} = ?", (uid,))["n"]
                for t, c in TABLES.items()}

    def test_confirmation_page(self):
        page = self.client.get("/profile/delete")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"cannot be undone", page.data)
        self.assertIn(b"/profile/delete", self.client.get("/profile/").data)

    def test_requires_password_and_typed_confirmation(self):
        self.assertEqual(self.post("/profile/delete", {"password": "secret123", "confirm": "delete"}).status_code, 400)
        self.assertEqual(self.post("/profile/delete", {"password": "wrongpass", "confirm": "DELETE"}).status_code, 400)
        self.assertIsNotNone(self.user())

    def test_all_personal_data_removed(self):
        self.fill_everything()
        self.logout()
        self.register(email="bob@example.com")         # another user whose data must survive
        bob = self.user("bob@example.com")["id"]
        self.post("/body-weight", {"entry_date": "2026-10-01", "weight": "90"})
        self.logout()
        self.login()
        before = self.counts(self.uid)
        self.assertTrue(all(before.values()), before)   # every table had data for Ana
        r = self.post("/profile/delete", {"password": "secret123", "confirm": "DELETE"})
        self.assertEqual(r.status_code, 302)
        self.assertIsNone(self.user())
        self.assertEqual(set(self.counts(self.uid).values()), {0})
        self.assertEqual(query_all("SELECT id FROM session_sets"), [])
        self.assertEqual(query_all("SELECT id FROM template_exercises"), [])
        self.assertEqual(self.counts(bob)["body_weights"], 1)
        self.assertGreaterEqual(len(query_all("SELECT id FROM exercises WHERE created_by IS NULL")), 50)

    def test_logged_out_and_cannot_log_in(self):
        self.post("/profile/delete", {"password": "secret123", "confirm": "DELETE"})
        self.assertEqual(self.client.get("/dashboard").status_code, 302)
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.register().status_code, 302)   # email is free again


class RestTimerTests(Sprint2Case):
    def test_timer_on_active_workout(self):
        sid = self.start()
        page = self.client.get(f"/workouts/{sid}").data.decode()
        self.assertIn('id="rest-timer"', page)
        self.assertIn('data-default="90"', page)
        self.assertIn('<option value="90" selected>1:30</option>', page)
        self.assertIn("workout.js", page)

    def test_no_timer_on_finished_workout(self):
        sid, _ = self.finished_workout()
        self.assertNotIn('id="rest-timer"', self.client.get(f"/workouts/{sid}").data.decode())

    def test_script_starts_on_set_and_alerts(self):
        js = self.client.get("/static/workout.js").data.decode()
        self.assertIn('form.add-set', js)        # starts when a set is completed
        self.assertIn("fitplus:rest-default", js)  # adjustable default, remembered
        self.assertIn("Rest over", js)            # alert when time is up
        self.assertIn("navigator.vibrate", js)
