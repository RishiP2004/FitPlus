"""PB-43 assign templates to days (weekly calendar), PB-44 repeat weekly,
PB-45 scheduled workouts marked done automatically."""
from datetime import timedelta

from app.db import execute, query_all
from app.planner import occurrences, upcoming
from app.stats import week_start
from app.util import local_today, utcnow
from tests.sprint2 import Sprint2Case


class ScheduleTests(Sprint2Case):
    def setUp(self):
        super().setUp()
        self.tid = self.make_template("Leg day")
        self.today = local_today()

    def add(self, day, repeat=False, tid=None):
        data = {"template_id": tid or self.tid, "date": day.isoformat()}
        if repeat:
            data["repeat"] = "1"
        return self.post("/schedule/add", data)

    def occ(self, start, days):
        with self.app.test_request_context():
            return occurrences(self.uid, start, start + timedelta(days=days))

    # PB-43
    def test_weekly_calendar_view(self):
        page = self.client.get("/schedule/").data.decode()
        start = week_start(self.today)
        self.assertIn(f"Week of {start:%b} {start.day}", page)
        for day in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"):
            self.assertIn(f"<h2 id=\"day-", page)
            self.assertIn(day, page)
        self.assertIn("Today", page)

    def test_assign_template_to_day(self):
        day = self.today + timedelta(days=1)
        self.add(day)
        page = self.client.get(f"/schedule/?week={day.isoformat()}").data.decode()
        self.assertIn("Leg day", page)
        self.assertEqual([o["date"] for o in self.occ(self.today, 7)], [day])

    def test_week_navigation(self):
        nxt = week_start(self.today) + timedelta(days=7)
        self.add(nxt + timedelta(days=2))
        this_week = self.client.get("/schedule/").data.decode()
        self.assertIn(f"week={nxt.isoformat()}", this_week)
        self.assertNotIn(">Leg day</a>", this_week)
        self.assertIn(">Leg day</a>", self.client.get(f"/schedule/?week={nxt.isoformat()}").data.decode())

    def test_validation(self):
        self.add(self.today - timedelta(days=1))                    # past
        self.post("/schedule/add", {"template_id": 999, "date": self.today.isoformat()})
        self.assertEqual(query_all("SELECT id FROM scheduled_workouts"), [])

    def test_other_users_template_rejected(self):
        self.logout()
        self.register(email="bob@example.com")
        self.add(self.today)
        self.assertEqual(query_all("SELECT id FROM scheduled_workouts"), [])

    # PB-44
    def test_repeat_weekly(self):
        self.add(self.today, repeat=True)
        dates = [o["date"] for o in self.occ(self.today, 27)]
        self.assertEqual(dates, [self.today + timedelta(days=7 * i) for i in range(4)])
        later = self.today + timedelta(days=21)
        self.assertIn(">Leg day</a>", self.client.get(f"/schedule/?week={later.isoformat()}").data.decode())

    def test_repeat_from_template_page(self):
        self.post(f"/templates/{self.tid}/schedule",
                  {"scheduled_date": self.today.isoformat(), "repeat": "1"})
        self.assertEqual(len(self.occ(self.today, 14)), 3)
        self.assertIn(f"Every {self.today:%A}", self.client.get(f"/templates/{self.tid}").data.decode())

    def test_stop_repeating_keeps_earlier_weeks(self):
        self.add(self.today, repeat=True)
        item = query_all("SELECT id FROM scheduled_workouts")[0]["id"]
        stop = self.today + timedelta(days=14)
        self.post(f"/schedule/{item}/remove", {"from_date": stop.isoformat()})
        dates = [o["date"] for o in self.occ(self.today, 40)]
        self.assertEqual(dates, [self.today, self.today + timedelta(days=7)])

    def test_remove_one_off(self):
        self.add(self.today + timedelta(days=2))
        item = query_all("SELECT id FROM scheduled_workouts")[0]["id"]
        self.post(f"/schedule/{item}/remove", {"from_date": (self.today + timedelta(days=2)).isoformat()})
        self.assertEqual(query_all("SELECT id FROM scheduled_workouts"), [])

    # PB-45
    def test_marked_done_when_logged(self):
        self.add(self.today)
        self.assertFalse(self.occ(self.today, 0)[0]["done"])
        sid = self.start(self.tid)
        self.add_set(sid, self.items(sid)[0]["id"])
        self.assertFalse(self.occ(self.today, 0)[0]["done"])   # not until it's finished
        self.post(f"/workouts/{sid}/finish")
        self.assertTrue(self.occ(self.today, 0)[0]["done"])
        self.assertIn("✓ Done", self.client.get("/schedule/").data.decode())

    def test_done_workout_no_longer_next_on_dashboard(self):
        self.add(self.today, repeat=True)
        dash = self.client.get("/dashboard").data.decode().split('id="next-title"')[1]
        self.assertIn("Today", dash.split("</section>")[0])
        sid = self.start(self.tid)
        self.add_set(sid, self.items(sid)[0]["id"])
        self.post(f"/workouts/{sid}/finish")
        dash = self.client.get("/dashboard").data.decode().split('id="next-title"')[1].split("</section>")[0]
        nxt = self.today + timedelta(days=7)
        self.assertIn(f"{nxt:%A, %b} {nxt.day}", dash)
        with self.app.test_request_context():
            self.assertEqual(upcoming(self.uid, limit=1)[0]["date"], nxt)

    def test_other_template_or_day_does_not_count(self):
        other = self.make_template("Arm day")
        self.add(self.today)
        sid = self.start(other)
        self.add_set(sid, self.items(sid)[0]["id"])
        self.post(f"/workouts/{sid}/finish")
        self.assertFalse(self.occ(self.today, 0)[0]["done"])

    def test_missed_past_day_shown(self):
        execute("INSERT INTO scheduled_workouts (user_id, template_id, scheduled_date, repeat_weekly, "
                "created_at) VALUES (?, ?, ?, ?, ?)",
                (self.uid, self.tid, self.today - timedelta(days=1), False, utcnow()))
        page = self.client.get(f"/schedule/?week={(self.today - timedelta(days=1)).isoformat()}").data.decode()
        self.assertIn("Missed", page)
