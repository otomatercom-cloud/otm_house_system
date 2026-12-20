import secrets

from odoo import _, api, fields, models


class OtmElectionBooth(models.Model):
    _name = "otm.election.booth"
    _description = "Voting Booth (tablet / phone)"
    _order = "election_id, name"

    name = fields.Char(string="Booth", required=True)
    election_id = fields.Many2one("otm.election", required=True, ondelete="cascade", index=True)
    active = fields.Boolean(default=True)
    token = fields.Char(string="Device Token", required=True, readonly=True, copy=False, index=True,
                        default=lambda s: secrets.token_urlsafe(24))
    booth_url = fields.Char(compute="_compute_booth_url", string="Booth Link")
    voter_url = fields.Char(compute="_compute_booth_url", string="Voting Tablet Link",
                            help="Open on the voting tablet. The officer enables voters from the Officer Console.")
    current_ballot_id = fields.Many2one("otm.election.ballot", string="Voter at booth", ondelete="set null")
    failed_attempts = fields.Integer(default=0)
    locked_until = fields.Datetime()

    _token_uniq = models.Constraint("unique(token)", "Token must be unique.")

    @api.depends("token")
    def _compute_booth_url(self):
        base = (self.env["ir.config_parameter"].sudo().get_param("otm_election.web_url") or "").rstrip("/")
        for rec in self:
            rec.booth_url = f"{base}/booth?t={rec.token}" if base else f"/booth?t={rec.token}"
            rec.voter_url = f"{rec.booth_url}&m=voter"

    def action_regenerate_token(self):
        for rec in self:
            rec.token = secrets.token_urlsafe(24)
        return True

    def action_release(self):
        for rec in self:
            ballot = rec.current_ballot_id
            if ballot and ballot.state == "enabled":
                ballot.sudo().write({"state": "pending", "booth_id": False})
            rec.current_ballot_id = False
        return True

    def action_unlock_pin(self):
        self.write({"failed_attempts": 0, "locked_until": False})
        return True
