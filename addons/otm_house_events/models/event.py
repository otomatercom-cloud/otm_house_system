import pytz

from odoo import _, api, fields, models
from odoo.exceptions import UserError


def to_local(env, dt):
    """UTC naive datetime -> aware datetime in the user's / company's timezone."""
    if not dt:
        return None
    user = env.user
    tzname = user.tz if (user and not user._is_public() and user.tz) else None
    tzname = tzname or env.company.sudo().partner_id.tz or "Asia/Kolkata"
    return pytz.utc.localize(dt).astimezone(pytz.timezone(tzname))


class OtmHouseEvent(models.Model):
    _name = "otm.house.event"
    _description = "House Event"
    _inherit = ["mail.thread"]
    _order = "start_datetime, sequence, id"

    name = fields.Char(string="Event", required=True, tracking=True)
    sequence = fields.Integer(default=10)
    programme_id = fields.Many2one("otm.house.programme", string="Programme", required=True,
                                   ondelete="cascade", index=True)
    category_id = fields.Many2one("otm.house.event.category", string="Category", index=True)
    start_datetime = fields.Datetime(string="Starts", tracking=True)
    end_datetime = fields.Datetime(string="Ends")
    event_date = fields.Date(string="Day", compute="_compute_event_date", store=True, index=True)
    venue = fields.Char(string="Venue / Stage")
    description = fields.Text(string="Details / Rules")
    participation_type = fields.Selection(
        [("individual", "Individual"), ("group", "Group / Team")], string="Type",
        default="individual", required=True)
    max_per_house = fields.Integer(
        string="Max entries per house", default=0, help="0 = unlimited.")
    points_first = fields.Integer(string="1st place points", default=5)
    points_second = fields.Integer(string="2nd place points", default=3)
    points_third = fields.Integer(string="3rd place points", default=1)
    participation_points = fields.Integer(
        string="Participation points", default=0,
        help="Given to every entry that attended (on top of place points).")
    state = fields.Selection(
        [("scheduled", "Scheduled"), ("live", "Live"), ("completed", "Results Declared"),
         ("cancelled", "Cancelled")],
        default="scheduled", required=True, tracking=True, index=True)
    entry_ids = fields.One2many("otm.house.event.entry", "event_id", string="Participants & Results")
    entry_count = fields.Integer(compute="_compute_counts", string="Entries")
    student_count = fields.Integer(compute="_compute_counts", string="Students")
    winner_text = fields.Char(compute="_compute_winner_text", string="Winner")

    @api.depends("start_datetime")
    def _compute_event_date(self):
        for rec in self:
            local = to_local(rec.env, rec.start_datetime)
            rec.event_date = local.date() if local else False

    @api.depends("entry_ids", "entry_ids.student_ids")
    def _compute_counts(self):
        for rec in self:
            rec.entry_count = len(rec.entry_ids)
            rec.student_count = len(rec.entry_ids.student_ids)

    @api.depends("entry_ids.position", "entry_ids.entry_name", "entry_ids.house_id", "state")
    def _compute_winner_text(self):
        for rec in self:
            winners = rec.entry_ids.filtered(lambda e: e.position == "1")
            rec.winner_text = (", ".join(f"{e.entry_name} ({e.house_id.name})" for e in winners)
                               if rec.state == "completed" and winners else False)

    # ---- workflow ------------------------------------------------------
    def action_go_live(self):
        self.write({"state": "live"})

    def action_declare_results(self):
        for rec in self:
            if not rec.entry_ids.filtered(lambda e: e.position == "1"):
                raise UserError(_("Mark at least one entry as 1st place before declaring results."))
            rec.state = "completed"
            rec.message_post(body=_("Results declared. Winner: %s", rec.winner_text or "-"))

    def action_reopen(self):
        self.write({"state": "scheduled"})

    def action_cancel(self):
        self.write({"state": "cancelled"})
