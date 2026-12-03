"""Final sprint regression tests: workouts left open for days (bug found in system testing)."""
from datetime import timedelta

from app.db import execute
from tests.sprint2 import Sprint2Case


class StaleWorkoutTests(Sprint2Case):
    def backdate(self, sid, item, days, set_minutes_after=40):
        start = self.session(sid)["started_at"] - timedelta(days=days)
        execute("UPDATE workout_sessions SET started_at = ? WHERE id = ?", (start, sid))
        execute("UPDATE session_sets SET logged_at = ? WHERE session_exercise_id = ?",
                (start + timedelta(minutes=set_minutes_after), item))
        return start

    def test_sets_record_when_they_were_logged(self):
        sid = self.start()
        item = self.add_exercise(sid, "Deadlift")
        self.add_set(sid, item)
        self.assertIsNotNone(self.sets(item)[0]["logged_at"])

    def test_forgotten_workout_shows_warning(self):
        sid = self.start()
        item = self.add_exercise(sid, "Deadlift")
        self.add_set(sid, item)
        self.backdate(sid, item, days=27)
        page = self.client.get(f"/workouts/{sid}").data.decode()
        self.assertIn("This workout is still open from", page)
        self.assertIn("Finish it", page)

    def test_finishing_forgotten_workout_uses_last_set_time(self):
        sid = self.start()
        item = self.add_exercise(sid, "Deadlift")
        self.add_set(sid, item)
        start = self.backdate(sid, item, days=27, set_minutes_after=40)
        r = self.post(f"/workouts/{sid}/finish", follow_redirects=True)
        self.assertIn(b"used the time of your last set", r.data)
        row = self.session(sid)
        self.assertEqual(row["duration_seconds"], 40 * 60)
        self.assertEqual(row["finished_at"], start + timedelta(minutes=40))
        self.assertIn(b"40 min", self.client.get("/history").data)

    def test_old_sets_without_time_give_zero_not_weeks(self):
        sid = self.start()
        item = self.add_exercise(sid, "Deadlift")
        self.add_set(sid, item)
        self.backdate(sid, item, days=27)
        execute("UPDATE session_sets SET logged_at = NULL")
        self.post(f"/workouts/{sid}/finish")
        self.assertLess(self.session(sid)["duration_seconds"], 60)

    def test_normal_workout_unchanged(self):
        sid = self.start()
        item = self.add_exercise(sid, "Deadlift")
        self.add_set(sid, item)
        self.assertNotIn("still open from", self.client.get(f"/workouts/{sid}").data.decode())
        execute("UPDATE workout_sessions SET started_at = ? WHERE id = ?",
                (self.session(sid)["started_at"] - timedelta(minutes=50), sid))
        self.post(f"/workouts/{sid}/finish")
        self.assertAlmostEqual(self.session(sid)["duration_seconds"], 50 * 60, delta=5)

    def test_elapsed_shows_days_in_script(self):
        js = self.client.get("/static/workout.js").data.decode()
        self.assertIn("open for ", js)
