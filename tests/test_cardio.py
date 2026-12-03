"""PB-39 log cardio, PB-40 km/mi units and weekly totals."""
from datetime import timedelta

from app.db import query_all
from app.goals import user_goals
from app.util import local_today
from tests.sprint2 import Sprint2Case

IMPERIAL = {"unit_system": "imperial", "age": "25", "weight": "170", "height": "70",
            "fitness_level": "Beginner", "goal": "Improve endurance"}


class CardioTests(Sprint2Case):
    def log(self, **data):
        base = {"activity": "Running", "performed_on": local_today().isoformat(),
                "duration_minutes": "30", "distance": "5", "distance_unit": "km", "calories": "300"}
        return self.post("/cardio/", {**base, **data})

    def rows(self):
        return query_all("SELECT * FROM cardio_sessions ORDER BY id")

    # PB-39
    def test_log_duration_distance_calories_with_date(self):
        r = self.log()
        self.assertEqual(r.status_code, 302)
        row = self.rows()[0]
        self.assertEqual((row["activity"], row["duration_minutes"], row["distance_km"], row["calories"]),
                         ("Running", 30, 5, 300))
        self.assertEqual(row["performed_on"], local_today())
        self.assertIn(b"30 min", self.client.get("/cardio/").data)

    def test_distance_and_calories_optional(self):
        self.log(activity="Elliptical", distance="", calories="")
        row = self.rows()[0]
        self.assertIsNone(row["distance_km"])
        self.assertIsNone(row["calories"])

    def test_validation(self):
        future = (local_today() + timedelta(days=1)).isoformat()
        for bad in [{"activity": "Jousting"}, {"duration_minutes": "0"}, {"duration_minutes": ""},
                    {"performed_on": future}, {"distance": "-3"}, {"calories": "lots"}]:
            self.assertEqual(self.log(**bad).status_code, 400, bad)
        self.assertEqual(self.rows(), [])

    def test_delete_with_confirmation(self):
        self.log()
        cid = self.rows()[0]["id"]
        self.assertIn(b"Delete session", self.client.get(f"/cardio/{cid}/delete").data)
        self.post(f"/cardio/{cid}/delete")
        self.assertEqual(self.rows(), [])

    def test_private(self):
        self.log()
        cid = self.rows()[0]["id"]
        self.logout()
        self.register(email="bob@example.com")
        self.assertEqual(self.post(f"/cardio/{cid}/delete").status_code, 404)
        self.assertIn(b"No cardio logged yet", self.client.get("/cardio/").data)

    # PB-40
    def test_miles_converted_and_shown(self):
        self.post("/profile/", IMPERIAL)
        self.log(distance="3.1", distance_unit="mi")
        self.assertAlmostEqual(self.rows()[0]["distance_km"], 4.989, places=2)
        page = self.client.get("/cardio/").data.decode()
        self.assertIn("Distance (mi)", page)
        self.assertIn("<td>3.1</td>", page)

    def test_km_entry_shown_in_miles_for_imperial_user(self):
        self.post("/profile/", IMPERIAL)
        self.log(distance="10", distance_unit="km")
        self.assertIn("<td>6.21</td>", self.client.get("/cardio/").data.decode())

    def test_weekly_totals(self):
        self.log(duration_minutes="30", distance="5", calories="300")
        self.log(activity="Cycling", duration_minutes="45", distance="15", calories="400")
        self.log(performed_on=(local_today() - timedelta(days=14)).isoformat())  # not this week
        page = self.client.get("/cardio/").data.decode()
        week = page.split('id="cardio-week"')[1].split("</section>")[0]
        self.assertIn("<strong>2</strong> sessions", week)
        self.assertIn("<strong>75</strong> min", week)
        self.assertIn("<strong>20</strong> km", week)
        self.assertIn("<strong>700</strong> kcal", week)

    def test_counted_in_dashboard_and_weekly_goal(self):
        self.post("/goals/", {"goal_type": "workouts_per_week", "target_workouts": "4"})
        self.finished_workout()
        self.log()
        dash = self.client.get("/dashboard").data.decode().split('id="week-title"')[1].split("</section>")[0]
        self.assertIn("<strong>2</strong> workouts of 4 planned", dash)
        self.assertIn("Cardio: 1 session", dash)
        with self.app.test_request_context():
            self.assertEqual(user_goals(self.uid, "kg")[0]["percent"], 50)

    def test_listed_in_history(self):
        self.log(activity="Rowing")
        self.assertIn(b"<strong>Rowing</strong>", self.client.get("/history").data)
