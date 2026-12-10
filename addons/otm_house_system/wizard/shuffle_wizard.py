from markupsafe import escape

from odoo import _, fields, models
from odoo.exceptions import UserError


class OtmHouseShuffleWizard(models.TransientModel):
    _name = "otm.house.shuffle.wizard"
    _description = "Shuffle & Distribute Students"

    programme_id = fields.Many2one("otm.house.programme", required=True, readonly=True)
    only_unassigned = fields.Boolean(
        string="Only students without a house",
        help="Keep existing assignments and distribute just the new students.")
    balance_gender = fields.Boolean(string="Balance Boys / Girls", default=True)
    balance_class = fields.Boolean(string="Equal split of every Course / Class", default=True)
    seed = fields.Char(string="Seed (optional)",
                       help="Same seed + same students = same result. Leave blank for random.")
    plan_json = fields.Text(readonly=True)
    used_seed = fields.Char(readonly=True)
    preview_html = fields.Html(readonly=True, sanitize=False)

    def _reopen(self):
        return {
            "type": "ir.actions.act_window", "res_model": self._name, "res_id": self.id,
            "view_mode": "form", "target": "new",
        }

    def action_preview(self):
        self.ensure_one()
        prog = self.programme_id
        plan, seed = prog._build_plan(
            only_unassigned=self.only_unassigned, balance_gender=self.balance_gender,
            balance_class=self.balance_class, seed=self.seed)
        if not plan:
            raise UserError(_("No students to distribute."))
        students = {s.id: s for s in prog.student_ids}
        # Table shows ONLY the students being placed by this run (existing ones stay out of it).
        courses = sorted({(students[i].class_name or "-") for i in plan})
        right = "style='text-align:right'"
        rows, names = [], []
        for house in prog.house_ids.sorted("sequence"):
            sids = [sid for sid, hid in plan.items() if hid == house.id]
            boys = sum(1 for i in sids if students[i].gender == "male")
            girls = sum(1 for i in sids if students[i].gender == "female")
            per = {c: 0 for c in courses}
            for i in sids:
                per[students[i].class_name or "-"] += 1
            dot = ("<span style='display:inline-block;width:12px;height:12px;border-radius:50%%;"
                   "background:%s;margin-right:6px'></span>" % (house.color or "#999"))
            cells = "".join("<td %s>%s</td>" % (right, per[c]) for c in courses)
            after = len(sids) + (len(house.student_ids) if self.only_unassigned else 0)
            rows.append("<tr><td>%s%s</td><td %s><b>%s</b></td><td %s>%s</td><td %s>%s</td>%s"
                        "<td %s class='text-muted'>%s</td></tr>"
                        % (dot, escape(house.name), right, len(sids), right, boys, right, girls,
                           cells, right, after))
            lst = ", ".join(escape(students[i].name) for i in sorted(sids, key=lambda i: students[i].name))
            names.append("<p><b>%s%s</b> <span class='text-muted'>(%s)</span><br/>%s</p>"
                         % (dot, escape(house.name), len(sids), lst or "-"))
        note = (_("%(n)s students will be placed. %(e)s existing students keep their house.",
                  n=len(plan), e=len(prog.student_ids) - len(plan))
                if self.only_unassigned else
                _("ALL %s students will be re-shuffled; existing houses will change.", len(plan)))
        html = ("<p><b>%s</b></p><table class='table table-sm'><thead><tr><th>House</th>"
                "<th %s>In this shuffle</th><th %s>Boys</th><th %s>Girls</th>%s"
                "<th %s>House total after</th></tr></thead><tbody>%s</tbody></table>%s"
                % (escape(note), right, right, right,
                   "".join("<th %s>%s</th>" % (right, escape(c)) for c in courses),
                   right, "".join(rows), "".join(names)))
        self.write({"plan_json": prog._plan_to_json(plan), "used_seed": seed,
                    "preview_html": html})
        return self._reopen()

    def action_apply(self):
        self.ensure_one()
        if not self.plan_json:
            raise UserError(_("Click 'Preview' first."))
        prog = self.programme_id
        prog._apply_plan(prog._plan_from_json(self.plan_json), self.used_seed)
        return {"type": "ir.actions.act_window_close"}
