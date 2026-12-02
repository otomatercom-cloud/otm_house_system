from odoo import _, fields, models
from odoo.exceptions import UserError


class OtmElectionVote(models.Model):
    """Anonymous vote. Deliberately has NO voter, booth, house or timestamp."""
    _name = "otm.election.vote"
    _description = "Anonymous Vote"
    _log_access = False

    election_id = fields.Many2one("otm.election", required=True, ondelete="cascade", index=True)
    post_id = fields.Many2one("otm.election.post", required=True, ondelete="cascade", index=True)
    candidate_id = fields.Many2one("otm.election.candidate", ondelete="restrict", index=True,
                                   help="Empty = NOTA / skipped")

    def write(self, vals):
        if not self.env.su:
            raise UserError(_("Votes cannot be edited."))
        return super().write(vals)

    def unlink(self):
        if not self.env.su:
            raise UserError(_("Votes cannot be deleted."))
        return super().unlink()
