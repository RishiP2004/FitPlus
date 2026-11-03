"""PB-31 body weight chart, PB-32 weekly volume chart, PB-33 PR chart, PB-34 range selector."""
from datetime import timedelta

from app.db import execute
from app.util import local_today, utcnow
from tests.sprint2 import Sprint2Case


class ProgressTests(Sprint2Case):
    def page(self, query=""):
        r = self.client.get("/progress/" + query)
        self.assertEqual(r.status_code, 200)
        return r.data.decode()

    def section(self, page, title_id):
        return page.split(f'id="{title_id}"')[1].split("</section>")[0]

    def log_weight(self, days_ago, weight):
        day = (local_today() - timedelta(days=days_ago)).isoformat()
        self.post("/body-weight", {"entry_date": day, "weight": weight})

    def workout_days_ago(self, days, name="Deadlift", reps=5, weight=100):
        sid, item = self.finished_workout(name, reps, weight)
        execute("UPDATE workout_sessions SET started_at = ? WHERE id = ?",
                (utcnow() - timedelta(days=days), sid))
        return sid

    def test_empty_state(self):
        page = self.page()
        self.assertIn("No body weight entries in this range", page)
        self.assertIn("No finished workouts in this range", page)
        self.assertIn("Finish a workout to see your personal records", page)

    # PB-31
    def test_body_weight_chart(self):
        self.log_weight(20, "81")
        self.log_weight(10, "80")
        self.log_weight(1, "79.5")
        sec = self.section(self.page(), "bw-title")
        self.assertIn("<svg", sec)
        self.assertIn("<polyline", sec)
        self.assertEqual(sec.count("<circle"), 3)
        self.assertIn(": 79.5 kg</title>", sec)

    # PB-32
    def test_weekly_volume_chart(self):
        self.workout_days_ago(0, reps=5, weight=100)    # 500
        self.workout_days_ago(0, reps=10, weight=50)    # 500 -> same week 1000
        self.workout_days_ago(14, reps=5, weight=60)    # 300, two weeks earlier
        sec = self.section(self.page("?range=4w"), "vol-title")
        self.assertIn("<rect", sec)
        self.assertIn(": 1,000 kg</title>", sec)
        self.assertIn(": 300 kg</title>", sec)
        self.assertIn(": 0 kg</title>", sec)  # the empty week in between still shows

    # PB-33
    def test_pr_chart_per_exercise(self):
        self.workout_days_ago(20, "Deadlift", 5, 100)
        self.workout_days_ago(10, "Deadlift", 3, 120)
        self.workout_days_ago(5, "Deadlift", 5, 110)
        self.workout_days_ago(3, "Pull-Up", 8, 0)
        dl = self.ex("Deadlift")
        sec = self.section(self.page(f"?exercise={dl}"), "pr-title")
        self.assertIn("Personal record: Deadlift", sec)
        self.assertIn("<strong>120 kg</strong>", sec)
        self.assertEqual(sec.count("<circle"), 3)
        self.assertIn("Pull-Up", sec)  # exercise selector lists other exercises
        self.assertIn(f'value="{dl}" selected', sec)

    def test_pr_chart_default_is_most_recent_exercise(self):
        self.workout_days_ago(5, "Deadlift", 5, 100)
        self.workout_days_ago(1, "Pull-Up", 8, 0)
        self.assertIn("Personal record: Pull-Up", self.page())

    # PB-34
    def test_range_applies_to_all_charts(self):
        self.log_weight(60, "82")
        self.log_weight(5, "80")
        self.workout_days_ago(60, "Deadlift", 5, 100)
        self.workout_days_ago(5, "Deadlift", 5, 110)
        short = self.page("?range=4w")
        self.assertEqual(self.section(short, "bw-title").count("<circle"), 1)
        self.assertEqual(self.section(short, "pr-title").count("<circle"), 1)
        self.assertNotIn(": 500 kg</title>", self.section(short, "vol-title"))
        long = self.page("?range=3m")
        self.assertEqual(self.section(long, "bw-title").count("<circle"), 2)
        self.assertEqual(self.section(long, "pr-title").count("<circle"), 2)
        self.assertIn(": 500 kg</title>", self.section(long, "vol-title"))
        self.assertEqual(self.section(self.page("?range=all"), "bw-title").count("<circle"), 2)

    def test_range_options_and_default(self):
        page = self.page()
        for label in ("4 weeks", "3 months", "All time"):
            self.assertIn(label, page)
        self.assertIn('range=3m" aria-current="page"', page.replace("&amp;exercise=None", ""))
        self.assertEqual(self.client.get("/progress/?range=bogus").status_code, 200)

    def test_pounds(self):
        self.post("/profile/", {"unit_system": "imperial", "age": "25", "weight": "176",
                                "height": "70", "fitness_level": "Beginner", "goal": "Lose weight"})
        self.log_weight(1, "176")
        self.assertIn(": 176 lb</title>", self.section(self.page(), "bw-title"))

    def test_requires_login(self):
        self.logout()
        self.assertEqual(self.client.get("/progress/").status_code, 302)
