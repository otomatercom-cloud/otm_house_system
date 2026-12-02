from odoo.exceptions import UserError, ValidationError
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "otm_house_events")
class TestEvents(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.prog = env["otm.house.programme"].create({"name": "Arts Fest", "state": "shuffled", "visibility": "public"})
        cls.h1 = env["otm.house"].create({"name": "Eagle", "programme_id": cls.prog.id, "sequence": 1})
        cls.h2 = env["otm.house"].create({"name": "Lion", "programme_id": cls.prog.id, "sequence": 2})
        S = env["otm.house.student"]
        mk = lambda n, h: S.create({"name": n, "admission_no": n, "programme_id": cls.prog.id, "house_id": h.id})
        cls.a1, cls.a2, cls.b1 = mk("A1", cls.h1), mk("A2", cls.h1), mk("B1", cls.h2)
        cls.cat = env.ref("otm_house_events.cat_music")
        cls.ev = env["otm.house.event"].create({
            "name": "Solo Song", "programme_id": cls.prog.id, "category_id": cls.cat.id,
            "start_datetime": "2026-12-10 04:30:00", "participation_points": 1})
        E = env["otm.house.event.entry"]
        cls.e1 = E.create({"event_id": cls.ev.id, "student_ids": [(6, 0, cls.a1.ids)], "position": "1"})
        cls.e2 = E.create({"event_id": cls.ev.id, "student_ids": [(6, 0, cls.b1.ids)], "position": "2"})

    def test_points_and_leaderboard(self):
        self.assertEqual(self.e1.points, 6)
        self.assertEqual(self.e2.points, 4)
        self.assertEqual(self.prog._leaderboard()[0]["points"], 0)  # not declared yet
        self.ev.action_declare_results()
        board = self.prog._leaderboard()
        self.assertEqual(board[0]["house"], self.h1)
        self.assertEqual((board[0]["points"], board[0]["gold"], board[1]["silver"]), (6, 1, 1))
        self.assertEqual(self.h1.total_points, 6)
        self.assertEqual(self.prog.champion_house_id, self.h1)

    def test_validations(self):
        E = self.env["otm.house.event.entry"]
        with self.assertRaises(ValidationError):
            E.create({"event_id": self.ev.id, "student_ids": [(6, 0, self.a1.ids)]})  # duplicate
        with self.assertRaises(ValidationError):
            E.create({"event_id": self.ev.id, "student_ids": [(6, 0, (self.a2 | self.b1).ids)]})  # individual
        ev2 = self.env["otm.house.event"].create({"name": "X", "programme_id": self.prog.id})
        with self.assertRaises(UserError):
            ev2.action_declare_results()

    def test_api(self):
        self.ev.action_declare_results()
        r = self.url_open(f"/otm/house/api/leaderboard/{self.prog.id}").json()
        self.assertTrue(r["ok"])
        self.assertEqual(r["houses"][0]["name"], "Eagle")
        r = self.url_open(f"/otm/house/api/events/{self.prog.id}").json()
        self.assertEqual(r["events"][0]["winners"][0]["name"], "A1")
        r = self.url_open(f"/otm/house/api/event/{self.ev.id}").json()
        self.assertEqual(len(r["event"]["entries"]), 2)
