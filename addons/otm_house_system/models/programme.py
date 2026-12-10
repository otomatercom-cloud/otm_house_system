import json
import random

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class OtmHouseProgramme(models.Model):
    _name = "otm.house.programme"
    _description = "House Programme"
    _inherit = ["mail.thread"]
    _order = "id desc"

    name = fields.Char(string="Programme", required=True, tracking=True)
    academic_year = fields.Char(string="Academic Year", tracking=True)
    description = fields.Text(string="About")
    state = fields.Selection(
        [("draft", "Draft"), ("shuffled", "Distributed"), ("locked", "Locked")],
        string="Status", default="draft", required=True, tracking=True, index=True)
    visibility = fields.Selection(
        [("public", "Public"), ("login", "Login Required"), ("hidden", "Hidden")],
        string="Website Visibility", default="public", required=True, tracking=True)
    show_photos = fields.Boolean(string="Show Student Photos", default=True)
    show_admission_no = fields.Boolean(string="Show Admission No", default=False)
    house_ids = fields.One2many("otm.house", "programme_id", string="Houses")
    student_ids = fields.One2many("otm.house.student", "programme_id", string="Students List")
    house_count = fields.Integer(compute="_compute_counts", string="No. of Houses")
    student_count = fields.Integer(compute="_compute_counts", string="No. of Students")
    unassigned_count = fields.Integer(compute="_compute_counts", string="Unassigned")
    shuffle_count = fields.Integer(string="Shuffle Runs", readonly=True, default=0)
    last_shuffled_on = fields.Datetime(string="Last Shuffled", readonly=True)
    last_seed = fields.Char(string="Last Seed", readonly=True)
    company_id = fields.Many2one("res.company", default=lambda s: s.env.company)

    @api.depends("house_ids", "student_ids", "student_ids.house_id")
    def _compute_counts(self):
        for rec in self:
            rec.house_count = len(rec.house_ids)
            rec.student_count = len(rec.student_ids)
            rec.unassigned_count = len(rec.student_ids.filtered(lambda s: not s.house_id))

    # ---- actions -------------------------------------------------------
    def _check_unlocked(self):
        for rec in self:
            if rec.state == "locked":
                raise UserError(_("Programme '%s' is locked. Unlock it first.", rec.name))

    def action_open_import(self):
        self.ensure_one()
        self._check_unlocked()
        return self._wizard_action("otm.house.import.wizard", _("Import Students (Excel)"))

    def action_open_photos(self):
        self.ensure_one()
        return self._wizard_action("otm.house.photo.wizard", _("Upload Photos (ZIP)"))

    def action_open_shuffle(self):
        self.ensure_one()
        self._check_unlocked()
        if len(self.house_ids) < 2:
            raise UserError(_("Create at least 2 houses before shuffling."))
        if not self.student_ids:
            raise UserError(_("Import the student list first."))
        return self._wizard_action("otm.house.shuffle.wizard", _("Shuffle & Distribute"))

    def _wizard_action(self, model, title):
        return {
            "type": "ir.actions.act_window", "name": title, "res_model": model,
            "view_mode": "form", "target": "new",
            "context": {"default_programme_id": self.id},
        }

    def action_lock(self):
        for rec in self:
            if rec.unassigned_count:
                raise UserError(_("%s students are still without a house.", rec.unassigned_count))
            rec.state = "locked"

    def action_unlock(self):
        self.write({"state": "shuffled"})

    def action_reset_assignments(self):
        self._check_unlocked()
        self.student_ids.write({"house_id": False})
        self.house_ids.write({"captain_id": False})
        self.write({"state": "draft"})

    def action_view_last_shuffle(self):
        """Students placed or moved by the most recent shuffle."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "name": _("Assigned in last shuffle"),
            "res_model": "otm.house.student", "view_mode": "list,form",
            "domain": [("programme_id", "=", self.id), ("shuffle_no", "=", self.shuffle_count)],
            "context": {"default_programme_id": self.id, "search_default_group_house": 1},
        }

    def action_view_students(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "name": _("Students"),
            "res_model": "otm.house.student", "view_mode": "list,form",
            "domain": [("programme_id", "=", self.id)],
            "context": {"default_programme_id": self.id},
        }

    def action_view_houses(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "name": _("Houses"),
            "res_model": "otm.house", "view_mode": "kanban,list,form",
            "domain": [("programme_id", "=", self.id)],
            "context": {"default_programme_id": self.id},
        }

    # ---- shuffle engine ------------------------------------------------
    def _build_plan(self, only_unassigned=False, balance_gender=True,
                    balance_class=True, seed=None):
        """Return ({student_id: house_id}, seed).

        Course-wise equal split: every course (class_name) is dealt round-robin
        over the houses, so each course differs by at most 1 between houses.
        The houses that receive the extra student of a course are the ones with the
        smallest totals, so overall house sizes also stay within 1.
        Inside a course, boys and girls are dealt as one continuous sequence, so
        gender is balanced too."""
        self.ensure_one()
        houses = self.house_ids.sorted("sequence")
        if len(houses) < 2:
            raise UserError(_("Create at least 2 houses first."))
        seed = seed or str(random.SystemRandom().randint(100000, 999999))
        rng = random.Random(seed)
        hids = houses.ids
        total = {h: 0 for h in hids}
        course_cnt = {h: {} for h in hids}

        def course(s):
            return (s.class_name or "").strip().lower() if balance_class else ""

        pool = self.student_ids
        if only_unassigned:
            pool = self.student_ids.filtered(lambda s: not s.house_id)
            for s in self.student_ids - pool:
                hid = s.house_id.id
                if hid in total:
                    total[hid] += 1
                    c = course(s)
                    course_cnt[hid][c] = course_cnt[hid].get(c, 0) + 1

        groups = {}
        for s in pool:
            groups.setdefault(course(s), []).append(s)
        keys = list(groups)
        rng.shuffle(keys)
        plan = {}
        for c in keys:
            members = groups[c]
            rng.shuffle(members)
            if balance_gender:
                members.sort(key=lambda s: s.gender or "")  # stable: keeps shuffle inside gender
            order = sorted(hids, key=lambda h: (course_cnt[h].get(c, 0), total[h], rng.random()))
            for i, s in enumerate(members):
                h = order[i % len(order)]
                plan[s.id] = h
                total[h] += 1
                course_cnt[h][c] = course_cnt[h].get(c, 0) + 1
        return plan, seed

    def _apply_plan(self, plan, seed):
        self.ensure_one()
        self._check_unlocked()
        Student = self.env["otm.house.student"]
        run = self.shuffle_count + 1
        now = fields.Datetime.now()
        groups = {}  # (new house, old house) -> students that actually change
        for stu in Student.browse(list(plan)):
            hid = plan[stu.id]
            if stu.house_id.id != hid:  # untouched students keep their original stamp
                groups.setdefault((hid, stu.house_id.id), []).append(stu.id)
        for (hid, old), sids in groups.items():
            Student.browse(sids).write({"house_id": hid, "previous_house_id": old or False,
                                        "assigned_on": now, "shuffle_no": run})
        # captain must still belong to his house
        for house in self.house_ids:
            if house.captain_id and house.captain_id.house_id != house:
                house.captain_id = False
        self.write({
            "state": "shuffled",
            "shuffle_count": self.shuffle_count + 1,
            "last_shuffled_on": fields.Datetime.now(),
            "last_seed": seed,
        })
        self.message_post(body=_("Students distributed into %(h)s houses (seed %(s)s).",
                                 h=len(self.house_ids), s=seed))

    @staticmethod
    def _plan_to_json(plan):
        return json.dumps({str(k): v for k, v in plan.items()})

    @staticmethod
    def _plan_from_json(txt):
        return {int(k): v for k, v in json.loads(txt or "{}").items()}
