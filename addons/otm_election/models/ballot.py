import hashlib
import secrets

from odoo import _, fields, models
from odoo.exceptions import UserError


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

    online_hash = fields.Char(index=True, copy=False, groups="otm_election.group_election_manager",
                              help="SHA-256 of the personal online voting link. The link itself is never stored.")
    online_issued = fields.Boolean(string="Online link issued", compute="_compute_online_issued")

    def _compute_online_issued(self):
        for rec in self:
            rec.online_issued = bool(rec.sudo().online_hash)

    def _issue_online_link(self):
        """Create (or replace) the personal link. Returns the URL once; only its hash is kept."""
        self.ensure_one()
        if self.state != "pending":
            raise UserError(_("Only students who have not voted can get an online link."))
        token = secrets.token_urlsafe(24)
        self.sudo().online_hash = hashlib.sha256(token.encode()).hexdigest()
        base = (self.env["ir.config_parameter"].sudo().get_param("otm_election.web_url") or "").rstrip("/")
        return f"{base}/vote/{token}"

    def action_issue_online_link(self):
        self.ensure_one()
        if not self.env.user.has_group("otm_election.group_election_manager"):
            raise UserError(_("Only Election Managers can issue online links."))
        url = self._issue_online_link()
        return {"type": "ir.actions.client", "tag": "display_notification", "params": {
            "title": _("Online voting link for %s", self.student_id.name),
            "message": url, "type": "success", "sticky": True}}

    def action_revoke_online_link(self):
        self.sudo().write({"online_hash": False})
