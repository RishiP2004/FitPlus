"""PB-46 admin-only access, PB-47 add/edit presets, PB-48 remove presets."""
from click.testing import CliRunner

from app.admin import make_admin_command
from app.db import execute, query_one
from tests.sprint2 import Sprint2Case

NEW = {"name": "Cossack Squat", "muscle_group": "Quadriceps", "equipment": "Bodyweight",
       "instructions": "Shift side to side into a deep single-leg squat."}


class AdminTests(Sprint2Case):
    def make_admin(self):
        execute("UPDATE users SET is_admin = ? WHERE id = ?", (True, self.uid))

    def preset(self, name):
        return query_one("SELECT * FROM exercises WHERE name = ? AND created_by IS NULL", (name,))

    # PB-46
    def test_non_admins_blocked(self):
        eid = self.ex("Deadlift")
        for url in ["/admin/exercises", "/admin/exercises/new", f"/admin/exercises/{eid}/edit",
                    f"/admin/exercises/{eid}/remove"]:
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.assertEqual(self.post("/admin/exercises/new", NEW).status_code, 403)
        self.assertEqual(self.post(f"/admin/exercises/{eid}/remove").status_code, 403)
        self.assertIsNone(self.preset("Cossack Squat"))
        self.assertNotIn(b"/admin/exercises", self.client.get("/dashboard").data)

    def test_logged_out_redirected(self):
        self.logout()
        self.assertEqual(self.client.get("/admin/exercises").status_code, 302)

    def test_admin_page_and_nav(self):
        self.make_admin()
        page = self.client.get("/admin/exercises")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Barbell Bench Press", page.data)
        self.assertIn(b'href="/admin/exercises"', self.client.get("/dashboard").data)

    def test_make_admin_command(self):
        runner = CliRunner()
        with self.app.app_context():
            result = runner.invoke(make_admin_command, ["ANA@example.com"])
        self.assertIn("is now an admin", result.output)
        self.assertTrue(self.user()["is_admin"])
        self.assertNotEqual(runner.invoke(make_admin_command, ["nobody@example.com"]).exit_code, 0)

    # PB-47
    def test_add_preset_visible_to_everyone(self):
        self.make_admin()
        self.post("/admin/exercises/new", NEW)
        row = self.preset("Cossack Squat")
        self.assertIsNotNone(row)
        self.logout()
        self.register(email="bob@example.com")
        self.assertIn(b"Cossack Squat", self.client.get("/exercises/").data)

    def test_add_validation(self):
        self.make_admin()
        self.assertEqual(self.post("/admin/exercises/new", {**NEW, "instructions": ""}).status_code, 400)
        self.assertEqual(self.post("/admin/exercises/new", {**NEW, "name": "deadlift"}).status_code, 400)

    def test_edit_preset(self):
        self.make_admin()
        eid = self.ex("Deadlift")
        self.assertEqual(self.client.get(f"/admin/exercises/{eid}/edit").status_code, 200)
        self.post(f"/admin/exercises/{eid}/edit", {"name": "Conventional Deadlift",
                                                   "muscle_group": "Back", "equipment": "Barbell",
                                                   "instructions": "Updated instructions."})
        row = query_one("SELECT * FROM exercises WHERE id = ?", (eid,))
        self.assertEqual((row["name"], row["instructions"]), ("Conventional Deadlift", "Updated instructions."))

    def test_cannot_edit_custom_exercises(self):
        self.make_admin()
        self.post("/exercises/new", {**NEW, "name": "My Move"})
        cid = query_one("SELECT id FROM exercises WHERE name = 'My Move'")["id"]
        self.assertEqual(self.client.get(f"/admin/exercises/{cid}/edit").status_code, 404)

    # PB-48
    def test_remove_preset(self):
        self.make_admin()
        eid = self.ex("Push-Up")
        self.assertIn(b"Remove exercise", self.client.get(f"/admin/exercises/{eid}/remove").data)
        self.post(f"/admin/exercises/{eid}/remove")
        self.assertNotIn(b">Push-Up<", self.client.get("/exercises/").data)
        self.assertEqual(self.client.get(f"/exercises/{eid}").status_code, 404)
        tid = self.make_template("x", exercises=())
        self.post(f"/templates/{tid}/exercises", {"exercise_id": eid, "target_sets": 3, "target_reps": 5})
        self.assertIsNone(query_one("SELECT id FROM template_exercises WHERE template_id = ?", (tid,)))

    def test_removed_preset_kept_in_history(self):
        self.make_admin()
        sid, item = self.finished_workout("Push-Up", 20, 0)
        self.post(f"/admin/exercises/{self.ex('Push-Up')}/remove")
        self.assertIn(b"Push-Up", self.client.get(f"/workouts/{sid}").data)
        self.assertEqual(len(self.sets(item)), 1)

    def test_re_adding_removed_preset_restores_it(self):
        self.make_admin()
        eid = self.ex("Push-Up")
        self.post(f"/admin/exercises/{eid}/remove")
        self.post("/admin/exercises/new", {**NEW, "name": "Push-Up", "muscle_group": "Chest"})
        row = query_one("SELECT * FROM exercises WHERE id = ?", (eid,))
        self.assertIsNone(row["archived_at"])
