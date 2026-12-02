from odoo import fields, models


class OtmElectionBallot(models.Model):
    """One row per eligible voter. Records only WHETHER a student voted, never what.
    No timestamps (_log_access off) so voting order cannot be matched to votes."""
    _name = "otm.election.ballot"
    _description = "Voter Roll Entry"
    _order = "election_id, student_id"
    _log_access = False

    election_id = fields.Many2one("otm.election", required=True, ondelete="cascade", index=True)
    student_id = fields.Many2one("otm.house.student", required=True, ondelete="cascade", index=True)
    student_name = fields.Char(related="student_id.name", string="Voter Name")
    class_name = fields.Char(related="student_id.class_name", string="Class")
    house_id = fields.Many2one(related="student_id.house_id", string="House", store=True)
    state = fields.Selection([("pending", "Not voted"), ("enabled", "At booth"), ("voted", "Voted")],
                             default="pending", required=True, index=True)
    booth_id = fields.Many2one("otm.election.booth", ondelete="set null")

    _voter_uniq = models.Constraint("unique(election_id, student_id)", "Voter already on the roll.")
