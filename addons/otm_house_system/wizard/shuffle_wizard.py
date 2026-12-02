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
        rows = []
        courses = sorted({(s.class_name or "-") for s in prog.student_ids})
        def course_of(i):
            return students[i].class_name or "-"
        for house in prog.house_ids.sorted("sequence"):
            sids = [sid for sid, hid in plan.items() if hid == house.id]
            existing = house.student_ids if self.only_unassigned else prog.student_ids.browse()
            boys = sum(1 for i in sids if students[i].gender == "male") + \
                len(existing.filtered(lambda s: s.gender == "male"))
            girls = sum(1 for i in sids if students[i].gender == "female") + \
                len(existing.filtered(lambda s: s.gender == "female"))
            per = {c: 0 for c in courses}
            for i in sids:
                per[course_of(i)] += 1
            for st in existing:
                per[st.class_name or "-"] += 1
            cells = "".join("<td style='text-align:right'>%s</td>" % per[c] for c in courses)
            rows.append(
                "<tr><td><span style='display:inline-block;width:12px;height:12px;"
                "border-radius:50%%;background:%s;margin-right:6px'></span>%s</td>"
                "<td style='text-align:right'><b>%s</b></td>"
                "<td style='text-align:right'>%s</td><td style='text-align:right'>%s</td>%s</tr>"
                % (house.color or "#999", house.name, len(sids) + len(existing), boys, girls, cells))
        html = ("<table class='table table-sm'><thead><tr><th>House</th>"
                "<th style='text-align:right'>Students</th>"
                "<th style='text-align:right'>Boys</th><th style='text-align:right'>Girls</th>%s"
                "</tr></thead><tbody>%s</tbody></table>"
                % ("".join("<th style='text-align:right'>%s</th>" % c for c in courses), "".join(rows)))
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
