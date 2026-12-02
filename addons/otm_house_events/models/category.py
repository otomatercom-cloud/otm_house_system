from odoo import fields, models


class OtmHouseEventCategory(models.Model):
    _name = "otm.house.event.category"
    _description = "Event Category"
    _order = "sequence, id"

    name = fields.Char(required=True)
    emoji = fields.Char(string="Icon", default="🎯", help="One emoji shown on the website.")
    sequence = fields.Integer(default=10)

    _name_uniq = models.Constraint("unique(name)", "Category name must be unique.")
