"""PB-29 create goals, PB-30 goal progress."""
from datetime import timedelta

from app.db import execute, query_all
from app.goals import user_goals
from app.util import utcnow
from tests.sprint2 import Sprint2Case

PROFILE = {"unit_system": "metric", "age": "25", "weight": "80", "height": "175",
           "fitness_level": "Beginner", "goal": "Lose weight"}


class GoalTests(Sprint2Case):
    def add(self, **data):
        return self.post("/goals/", data)

    def goals(self):
        with self.app.test_request_context():
            return user_goals(self.uid, "kg")

    # PB-29
    def test_create_each_goal_type(self):
        self.post("/profile/", PROFILE)
        self.add(goal_type="target_weight", target_weight="75")
        self.add(goal_type="workouts_per_week", target_workouts="3")
        self.add(goal_type="lift_pr", exercise_id=self.ex("Deadlift"), target_lift="140")
        rows = query_all("SELECT goal_type, target_value, user_id FROM goals ORDER BY id")
        self.assertEqual([(r["goal_type"], r["target_value"]) for r in rows],
                         [("target_weight", 75), ("workouts_per_week", 3), ("lift_pr", 140)])
        self.assertTrue(all(r["user_id"] == self.uid for r in rows))
        page = self.client.get("/goals/").data.decode()
        for text in ("Reach 75 kg", "3 workouts per week", "Deadlift: 140 kg"):
            self.assertIn(text, page)

    def test_validation(self):
        self.assertEqual(self.add(goal_type="nope").status_code, 400)
        self.assertEqual(self.add(goal_type="workouts_per_week", target_workouts="0").status_code, 400)
        self.assertEqual(self.add(goal_type="lift_pr", target_lift="100").status_code, 400)
        # body weight goal needs a starting weight
        self.assertEqual(self.add(goal_type="target_weight", target_weight="70").status_code, 400)
        self.assertEqual(query_all("SELECT id FROM goals"), [])

    def test_goals_private(self):
        self.add(goal_type="workouts_per_week", target_workouts="3")
        gid = query_all("SELECT id FROM goals")[0]["id"]
        self.logout()
        self.register(email="bob@example.com")
        self.assertNotIn(b"workouts per week", self.client.get("/goals/").data)
        self.assertEqual(self.post(f"/goals/{gid}/delete").status_code, 404)

    def test_delete_with_confirmation(self):
        self.add(goal_type="workouts_per_week", target_workouts="3")
        gid = query_all("SELECT id FROM goals")[0]["id"]
        self.assertIn(b"Delete goal", self.client.get(f"/goals/{gid}/delete").data)
        self.post(f"/goals/{gid}/delete")
        self.assertEqual(query_all("SELECT id FROM goals"), [])

    # PB-30
    def test_weight_goal_progress_updates_with_new_entries(self):
        self.post("/profile/", PROFILE)                     # start 80 kg
        self.add(goal_type="target_weight", target_weight="70")
        self.assertEqual(self.goals()[0]["percent"], 0)
        self.post("/body-weight", {"entry_date": "2026-10-01", "weight": "75"})
        self.assertEqual(self.goals()[0]["percent"], 50)
        self.post("/body-weight", {"entry_date": "2026-10-08", "weight": "69"})
        goal = self.goals()[0]
        self.assertEqual(goal["percent"], 100)
        self.assertTrue(goal["achieved"])

    def test_weight_gain_goal(self):
        self.post("/profile/", {**PROFILE, "weight": "60"})
        self.add(goal_type="target_weight", target_weight="65")
        self.post("/body-weight", {"entry_date": "2026-10-01", "weight": "62"})
        self.assertEqual(self.goals()[0]["percent"], 40)

    def test_workouts_per_week_progress(self):
        self.add(goal_type="workouts_per_week", target_workouts="4")
        self.finished_workout()
        self.assertEqual(self.goals()[0]["percent"], 25)
        self.finished_workout()
        self.assertEqual(self.goals()[0]["percent"], 50)
        # a workout from last month doesn't count toward this week
        sid, _ = self.finished_workout()
        execute("UPDATE workout_sessions SET started_at = ? WHERE id = ?",
                (utcnow() - timedelta(days=30), sid))
        self.assertEqual(self.goals()[0]["percent"], 50)

    def test_lift_pr_progress(self):
        self.add(goal_type="lift_pr", exercise_id=self.ex("Deadlift"), target_lift="150")
        self.finished_workout("Deadlift", 5, 120)
        self.assertEqual(self.goals()[0]["percent"], 80)
        self.finished_workout("Deadlift", 1, 150)
        self.assertEqual(self.goals()[0]["percent"], 100)

    def test_progress_shown_as_percent(self):
        self.add(goal_type="lift_pr", exercise_id=self.ex("Deadlift"), target_lift="200")
        self.finished_workout("Deadlift", 5, 100)
        page = self.client.get("/goals/").data.decode()
        self.assertIn("50%", page)
        self.assertIn('aria-valuenow="50"', page)
