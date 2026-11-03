"""PB-35 workouts this week, PB-36 goal progress, PB-37 next scheduled and last workout,
PB-38 last performance while logging; plus template scheduling."""
from datetime import timedelta

from app.db import execute, query_all
from app.util import local_today, utcnow
from tests.sprint2 import Sprint2Case


class DashboardTests(Sprint2Case):
    def dash(self):
        return self.client.get("/dashboard").data.decode()

    def card(self, page, title_id):
        return page.split(f'id="{title_id}"')[1].split("</section>")[0]

    # PB-35
    def test_workouts_this_week(self):
        self.assertIn("<strong>0</strong> workouts", self.card(self.dash(), "week-title"))
        self.finished_workout()
        self.finished_workout()
        old, _ = self.finished_workout()
        execute("UPDATE workout_sessions SET started_at = ? WHERE id = ?",
                (utcnow() - timedelta(days=21), old))
        week = self.card(self.dash(), "week-title")
        self.assertIn("<strong>2</strong> workouts", week)
        self.assertIn('class="done today"', week)

    def test_week_shows_goal_target(self):
        self.post("/goals/", {"goal_type": "workouts_per_week", "target_workouts": "4"})
        self.finished_workout()
        self.assertIn("1</strong> workout of 4 planned", self.card(self.dash(), "week-title"))

    # PB-36
    def test_goal_progress_on_dashboard(self):
        self.post("/goals/", {"goal_type": "lift_pr", "exercise_id": self.ex("Deadlift"),
                              "target_lift": "200"})
        self.finished_workout("Deadlift", 5, 150)
        goals = self.card(self.dash(), "goals-title")
        self.assertIn("Deadlift: 200 kg", goals)
        self.assertIn("75%", goals)

    def test_no_goals_prompt(self):
        self.assertIn("Set a goal", self.card(self.dash(), "goals-title"))

    # PB-37
    def test_next_scheduled_and_last_workout(self):
        tid = self.make_template("Leg day", exercises=())
        later = (local_today() + timedelta(days=5)).isoformat()
        soon = (local_today() + timedelta(days=2)).isoformat()
        self.post(f"/templates/{tid}/schedule", {"scheduled_date": later})
        self.post(f"/templates/{tid}/schedule", {"scheduled_date": soon})
        sid, _ = self.finished_workout()
        execute("UPDATE workout_sessions SET name = 'Monday pull' WHERE id = ?", (sid,))
        card = self.card(self.dash(), "next-title")
        self.assertIn("Leg day", card)
        d = local_today() + timedelta(days=2)
        self.assertIn(f"{d:%A, %b} {d.day}", card)
        self.assertIn("Monday pull", card)
        self.assertIn(f"/workouts/{sid}", card)

    def test_nothing_scheduled(self):
        card = self.card(self.dash(), "next-title")
        self.assertIn("Nothing scheduled", card)
        self.assertIn("No finished workouts yet", card)

    def test_past_schedule_not_shown_as_next(self):
        tid = self.make_template("Leg day", exercises=())
        execute("INSERT INTO scheduled_workouts (user_id, template_id, scheduled_date, created_at) "
                "VALUES (?, ?, ?, ?)", (self.uid, tid, local_today() - timedelta(days=1), utcnow()))
        self.assertIn("Nothing scheduled", self.card(self.dash(), "next-title"))


class ScheduleTests(Sprint2Case):
    def test_schedule_validation_and_remove(self):
        tid = self.make_template("Leg day", exercises=())
        past = (local_today() - timedelta(days=1)).isoformat()
        self.post(f"/templates/{tid}/schedule", {"scheduled_date": past})
        self.post(f"/templates/{tid}/schedule", {"scheduled_date": "nope"})
        self.assertEqual(query_all("SELECT id FROM scheduled_workouts"), [])
        today = local_today().isoformat()
        self.post(f"/templates/{tid}/schedule", {"scheduled_date": today})
        self.post(f"/templates/{tid}/schedule", {"scheduled_date": today})  # duplicate ignored
        rows = query_all("SELECT id FROM scheduled_workouts")
        self.assertEqual(len(rows), 1)
        self.assertIn(b"Upcoming workouts", self.client.get("/templates/").data)
        self.post(f"/templates/scheduled/{rows[0]['id']}/remove")
        self.assertEqual(query_all("SELECT id FROM scheduled_workouts"), [])

    def test_cannot_touch_other_users_schedule(self):
        tid = self.make_template("Leg day", exercises=())
        self.post(f"/templates/{tid}/schedule", {"scheduled_date": local_today().isoformat()})
        sid = query_all("SELECT id FROM scheduled_workouts")[0]["id"]
        self.logout()
        self.register(email="bob@example.com")
        self.assertEqual(self.post(f"/templates/{tid}/schedule",
                                   {"scheduled_date": local_today().isoformat()}).status_code, 404)
        self.assertEqual(self.post(f"/templates/scheduled/{sid}/remove").status_code, 404)


class LastPerformanceTests(Sprint2Case):  # PB-38
    def test_previous_sets_shown_beside_exercise(self):
        sid, item = self.finished_workout("Deadlift", 5, 100)
        self.add_set(sid, item, 3, 110)
        new = self.start()
        new_item = self.add_exercise(new, "Deadlift")
        page = self.client.get(f"/workouts/{new}").data.decode()
        block = page.split(f'id="ex-{new_item}"')[1].split("</section>")[0]
        self.assertIn("Last time", block)
        self.assertIn("5 × 100 kg, 3 × 110 kg", block)
        # the add-set form is prefilled from last time's first set
        self.assertIn('name="weight" type="number" min="0" step="0.5" required value="100"', block)

    def test_suggests_next_set_after_logging(self):
        sid, item = self.finished_workout("Deadlift", 5, 100)
        self.add_set(sid, item, 3, 110)
        new = self.start()
        new_item = self.add_exercise(new, "Deadlift")
        self.add_set(new, new_item, 5, 100)
        block = self.client.get(f"/workouts/{new}").data.decode().split(f'id="ex-{new_item}"')[1]
        self.assertIn('required value="110"', block.split("</section>")[0])

    def test_no_hint_first_time(self):
        new = self.start()
        item = self.add_exercise(new, "Deadlift")
        block = self.client.get(f"/workouts/{new}").data.decode().split(f'id="ex-{item}"')[1]
        self.assertNotIn("Last time", block.split("</section>")[0])

    def test_uses_most_recent_previous_workout(self):
        a, item_a = self.finished_workout("Deadlift", 5, 100)
        b, item_b = self.finished_workout("Deadlift", 5, 120)
        new = self.start()
        item = self.add_exercise(new, "Deadlift")
        block = self.client.get(f"/workouts/{new}").data.decode().split(f'id="ex-{item}"')[1]
        self.assertIn("5 × 120 kg", block.split("</section>")[0])
        self.assertNotIn("5 × 100 kg", block.split("</section>")[0])
