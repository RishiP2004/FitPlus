"""PB-41 create custom exercise, PB-42 private and usable in templates."""
from app.db import query_all, query_one
from tests.sprint2 import Sprint2Case

SQUAT = {"name": "Landmine Squat", "muscle_group": "Quadriceps", "equipment": "Barbell",
         "instructions": "Hold the bar end at your chest and squat."}


class CustomExerciseTests(Sprint2Case):
    def create(self, **over):
        return self.post("/exercises/new", {**SQUAT, **over})

    def custom(self, name="Landmine Squat"):
        return query_one("SELECT * FROM exercises WHERE name = ? AND created_by IS NOT NULL", (name,))

    # PB-41
    def test_create_with_name_muscle_equipment(self):
        r = self.create()
        row = self.custom()
        self.assertIn(f"/exercises/{row['id']}", r.headers["Location"])
        self.assertEqual((row["muscle_group"], row["equipment"], row["created_by"]),
                         ("Quadriceps", "Barbell", self.uid))
        self.assertFalse(row["is_preset"])

    def test_saved_to_my_library(self):
        self.create()
        page = self.client.get("/exercises/").data.decode()
        self.assertIn("Landmine Squat", page)
        self.assertIn("tag-custom", page)
        detail = self.client.get(f"/exercises/{self.custom()['id']}").data.decode()
        self.assertIn("only you can see this", detail)

    def test_instructions_optional(self):
        self.create(name="Sled Push", muscle_group="Full Body", equipment="Other", instructions="")
        self.assertIsNotNone(self.custom("Sled Push"))

    def test_validation(self):
        self.assertEqual(self.create(name="").status_code, 400)
        self.assertEqual(self.create(muscle_group="Toes").status_code, 400)
        self.assertEqual(self.create(equipment="Spoon").status_code, 400)
        self.create()
        self.assertEqual(self.create(name="landmine squat").status_code, 400)  # duplicate
        self.assertEqual(len(query_all("SELECT id FROM exercises WHERE created_by IS NOT NULL")), 1)

    # PB-42
    def test_visible_only_to_creator(self):
        self.create()
        eid = self.custom()["id"]
        self.logout()
        self.register(email="bob@example.com")
        self.assertNotIn(b"Landmine Squat", self.client.get("/exercises/").data)
        self.assertEqual(self.client.get(f"/exercises/{eid}").status_code, 404)
        # and Bob can't sneak it into his template or workout
        tid = self.make_template("Bob's day", exercises=())
        self.post(f"/templates/{tid}/exercises", {"exercise_id": eid, "target_sets": 3, "target_reps": 5})
        self.assertEqual(query_all("SELECT id FROM template_exercises"), [])
        sid = self.start()
        self.post(f"/workouts/{sid}/exercises", {"exercise_id": eid})
        self.assertEqual(self.items(sid), [])

    def test_usable_in_templates_and_workouts(self):
        self.create()
        eid = self.custom()["id"]
        tid = self.make_template("Legs", exercises=())
        self.assertIn(b"Landmine Squat (Barbell, custom)", self.client.get(f"/templates/{tid}").data)
        self.post(f"/templates/{tid}/exercises", {"exercise_id": eid, "target_sets": 3, "target_reps": 8})
        sid = self.start(tid)
        item = self.items(sid)[0]
        self.assertEqual(item["exercise_id"], eid)
        self.add_set(sid, item["id"], 8, 40)
        self.post(f"/workouts/{sid}/finish")
        self.assertIn(b"Landmine Squat", self.client.get(f"/workouts/{sid}").data)
