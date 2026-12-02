from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class OtmHouseEventEntry(models.Model):
    _name = "otm.house.event.entry"
    _description = "Event Entry (participant or team) and result"
    _order = "event_id, position, id"

    event_id = fields.Many2one("otm.house.event", required=True, ondelete="cascade", index=True)
    programme_id = fields.Many2one(related="event_id.programme_id", store=True, index=True)
    category_id = fields.Many2one(related="event_id.category_id", store=True, index=True)
    event_state = fields.Selection(related="event_id.state", store=True, string="Event Status")
    student_ids = fields.Many2many("otm.house.student", string="Students",
                                   domain="[('programme_id', '=', programme_id)]")
    team_name = fields.Char(string="Team / Item name")
    entry_name = fields.Char(compute="_compute_entry_name", string="Entry")
    house_id = fields.Many2one("otm.house", string="House", compute="_compute_house",
                               store=True, index=True)
    attended = fields.Boolean(string="Attended", default=True)
    position = fields.Selection([("1", "1st"), ("2", "2nd"), ("3", "3rd")], string="Place", index=True)
    points = fields.Integer(string="Points", compute="_compute_points", store=True)

    @api.depends("student_ids", "team_name")
    def _compute_entry_name(self):
        for rec in self:
            names = ", ".join(rec.student_ids.mapped("name"))
            rec.entry_name = rec.team_name or names or _("(empty)")

    @api.depends("student_ids.house_id")
    def _compute_house(self):
        for rec in self:
            rec.house_id = rec.student_ids[:1].house_id

    @api.depends("position", "attended", "event_id.points_first", "event_id.points_second",
                 "event_id.points_third", "event_id.participation_points")
    def _compute_points(self):
        for rec in self:
            ev = rec.event_id
            pts = 0
            if rec.attended:
                pts = ev.participation_points + {
                    "1": ev.points_first, "2": ev.points_second, "3": ev.points_third,
                }.get(rec.position, 0)
            rec.points = pts

    @api.constrains("student_ids", "event_id", "position", "attended")
    def _check_entry(self):
        for rec in self:
            ev = rec.event_id
            if not rec.student_ids:
                raise ValidationError(_("Select at least one student."))
            if ev.participation_type == "individual" and len(rec.student_ids) != 1:
                raise ValidationError(_("'%s' is an individual event: one student per entry.", ev.name))
            if any(s.programme_id != ev.programme_id for s in rec.student_ids):
                raise ValidationError(_("All students must belong to the event's programme."))
            houses = rec.student_ids.mapped("house_id")
            if len(houses) != 1 or any(not s.house_id for s in rec.student_ids):
                raise ValidationError(_("All students of one entry must be in the same house."))
            if rec.position and not rec.attended:
                raise ValidationError(_("An absent entry cannot have a place."))
            others = self.search([("event_id", "=", ev.id), ("id", "!=", rec.id)])
            clash = rec.student_ids & others.student_ids
            if clash:
                raise ValidationError(_("Already entered in this event: %s", ", ".join(clash.mapped("name"))))
            if ev.max_per_house:
                n = self.search_count([("event_id", "=", ev.id), ("house_id", "=", houses.id)])
                if n > ev.max_per_house:
                    raise ValidationError(_("%(h)s already has the maximum of %(m)s entries in '%(e)s'.",
                                            h=houses.name, m=ev.max_per_house, e=ev.name))
