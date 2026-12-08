from odoo import api, fields, models


class OtmNews(models.Model):
    _name = "otm.news"
    _description = "News / Notification"
    _order = "pinned desc, publish_date desc, id desc"

    name = fields.Char(string="Title", required=True)
    kind = fields.Selection([("news", "News (article)"), ("notice", "Notification (short alert)")],
                            default="news", required=True, index=True)
    level = fields.Selection([("info", "Info"), ("success", "Good news / Result"), ("warning", "Important"),
                              ("urgent", "Urgent")], default="info", required=True)
    summary = fields.Char(help="Short text shown in lists and the notification bell.")
    body = fields.Html(string="Full story", sanitize=True)
    image = fields.Image(max_width=1600, max_height=1600)
    link_url = fields.Char(string="Link", help="Optional: website path (e.g. /leaderboard) or full URL.")
    programme_id = fields.Many2one("otm.house.programme", string="Programme",
                                   help="Optional: show only for this programme.")
    published = fields.Boolean(default=True)
    pinned = fields.Boolean(help="Keep at the top.")
    banner = fields.Boolean(string="Show as top banner", help="Show as a banner on every page while active.")
    publish_date = fields.Datetime(default=fields.Datetime.now, required=True, index=True)
    expiry_date = fields.Datetime(help="Hide automatically after this time.")
    is_live = fields.Boolean(compute="_compute_is_live", string="Live")

    @api.depends("published", "publish_date", "expiry_date")
    def _compute_is_live(self):
        now = fields.Datetime.now()
        for rec in self:
            rec.is_live = bool(rec.published and rec.publish_date <= now
                               and (not rec.expiry_date or rec.expiry_date > now))

    @api.model
    def _live_domain(self):
        now = fields.Datetime.now()
        return [("published", "=", True), ("publish_date", "<=", now),
                "|", ("expiry_date", "=", False), ("expiry_date", ">", now)]
