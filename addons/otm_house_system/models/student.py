from odoo import api, fields, models


class OtmHouseStudent(models.Model):
    _name = "otm.house.student"
    _description = "House Student"
    _order = "programme_id, house_id, class_name, name"

    name = fields.Char(string="Student Name", required=True, index=True)
    admission_no = fields.Char(string="Admission No", index=True)
    class_name = fields.Char(string="Course / Class", index=True)
    division = fields.Char(string="Division")
    gender = fields.Selection(
        [("male", "Boy"), ("female", "Girl"), ("other", "Other")], string="Gender", index=True)
    photo = fields.Image(string="Photo", max_width=640, max_height=640)
    programme_id = fields.Many2one("otm.house.programme", string="Programme",
                                   required=True, ondelete="cascade", index=True)
    house_id = fields.Many2one("otm.house", string="House", index=True,
                               domain="[('programme_id', '=', programme_id)]",
                               ondelete="set null")
    previous_house_id = fields.Many2one("otm.house", string="Previous House", readonly=True,
                                        help="House before the last change by a shuffle.")
    assigned_on = fields.Datetime(string="Assigned On", readonly=True,
                                  help="When the shuffle last placed/moved this student.")
    shuffle_no = fields.Integer(string="Shuffle #", readonly=True,
                                help="Number of the shuffle that last placed/moved this student.")
    house_color = fields.Char(related="house_id.color", string="House Colour")
    is_captain = fields.Boolean(compute="_compute_is_captain", string="Captain")

    _adm_uniq = models.Constraint(
        "unique(programme_id, admission_no)",
        "Admission number must be unique inside a programme.")

    @api.depends("house_id.captain_id")
    def _compute_is_captain(self):
        for rec in self:
            rec.is_captain = bool(rec.house_id and rec.house_id.captain_id == rec)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("admission_no"):
                vals["admission_no"] = False
        return super().create(vals_list)

    def write(self, vals):
        if "admission_no" in vals and not vals["admission_no"]:
            vals["admission_no"] = False
        if "house_id" in vals:
            for house in self.mapped("house_id"):
                if house.captain_id in self and house.id != vals["house_id"]:
                    house.captain_id = False
        return super().write(vals)
