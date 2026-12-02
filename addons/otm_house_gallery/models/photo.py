from odoo import fields, models


class OtmGalleryPhoto(models.Model):
    _name = "otm.gallery.photo"
    _description = "Gallery Photo"
    _order = "category_id, sequence, id"

    category_id = fields.Many2one("otm.gallery.category", required=True, ondelete="cascade", index=True)
    name = fields.Char()
    sequence = fields.Integer(default=10)
    remote_id = fields.Char(required=True, index=True)
    image = fields.Image(max_width=1600, max_height=1600, attachment=True)
    state = fields.Selection([("pending", "Pending"), ("done", "Ready"), ("failed", "Failed")],
                             default="pending", index=True)
    error = fields.Char()
    hidden = fields.Boolean(help="Hide this photo on the website.")

    _remote_uniq = models.Constraint("unique(category_id, remote_id)", "Photo already exists in this category.")
