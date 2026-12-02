from odoo import api, fields, models


class OtmHouse(models.Model):
    _name = "otm.house"
    _description = "House"
    _order = "programme_id, sequence, id"

    name = fields.Char(string="House Name", required=True)
    code = fields.Char(string="Short Code")
    sequence = fields.Integer(default=10)
    color = fields.Char(string="House Colour", default="#1d4ed8")
    motto = fields.Char(string="Motto")
    description = fields.Text(string="About House")
    logo = fields.Image(string="Crest / Logo", max_width=1024, max_height=1024)
    programme_id = fields.Many2one("otm.house.programme", string="Programme",
                                   required=True, ondelete="cascade", index=True)
    captain_id = fields.Many2one("otm.house.student", string="House Captain",
                                 domain="[('house_id', '=', id)]")
    student_ids = fields.One2many("otm.house.student", "house_id", string="House Members")
    student_count = fields.Integer(compute="_compute_counts", string="Students")
    boys_count = fields.Integer(compute="_compute_counts", string="Boys")
    girls_count = fields.Integer(compute="_compute_counts", string="Girls")
    active = fields.Boolean(default=True)

    @api.depends("student_ids", "student_ids.gender")
    def _compute_counts(self):
        for rec in self:
            rec.student_count = len(rec.student_ids)
            rec.boys_count = len(rec.student_ids.filtered(lambda s: s.gender == "male"))
            rec.girls_count = len(rec.student_ids.filtered(lambda s: s.gender == "female"))

    def action_view_members(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window", "name": self.name,
            "res_model": "otm.house.student", "view_mode": "list,form",
            "domain": [("house_id", "=", self.id)],
            "context": {"default_programme_id": self.programme_id.id,
                        "default_house_id": self.id},
        }
