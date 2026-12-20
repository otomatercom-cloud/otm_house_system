from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class OtmElectionPost(models.Model):
    _name = "otm.election.post"
    _description = "Election Post"
    _order = "election_id, sequence, id"

    name = fields.Char(string="Post", required=True)
    election_id = fields.Many2one("otm.election", required=True, ondelete="cascade", index=True)
    sequence = fields.Integer(default=10)
    scope = fields.Selection(
        [("school", "School-wide (everyone votes)"), ("house", "House-wise (only that house votes)")],
        string="Who votes", default="school", required=True)
    seats = fields.Integer(string="Seats", default=1, help="How many winners (per house for house-wise posts).")
    max_choices = fields.Integer(string="Votes per student", default=1,
                                 help="How many candidates one student may select for this post.")
    candidate_ids = fields.One2many("otm.election.candidate", "post_id", string="Candidates")
    candidate_count = fields.Integer(compute="_compute_candidate_count")
    nota_count = fields.Integer(string="NOTA / Skipped", compute="_compute_nota")

    _name_uniq = models.Constraint("unique(election_id, name)", "Post names must be unique per election.")

    @api.constrains("seats", "max_choices")
    def _check_numbers(self):
        for rec in self:
            if rec.seats < 1 or rec.max_choices < 1:
                raise ValidationError(_("Seats and votes per student must be at least 1."))

    @api.depends("candidate_ids")
    def _compute_candidate_count(self):
        for rec in self:
            rec.candidate_count = len(rec.candidate_ids)

    def _compute_nota(self):
        Vote = self.env["otm.election.vote"].sudo()
        for rec in self:
            if rec.election_id and rec.election_id._results_visible():
                rec.nota_count = Vote.search_count(
                    [("post_id", "=", rec.id), ("candidate_id", "=", False)])
            else:
                rec.nota_count = 0

    def _candidates_for(self, student):
        self.ensure_one()
        cands = self.candidate_ids.filtered(lambda c: c.state == "approved")
        if self.scope == "house":
            cands = cands.filtered(lambda c: c.house_id == student.house_id)
        return cands.sorted(lambda c: (c.number, c.id))

    def _applies_to(self, student):
        self.ensure_one()
        return self.scope == "school" or bool(student.house_id)
