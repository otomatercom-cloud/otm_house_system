from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class OtmElectionCandidate(models.Model):
    _name = "otm.election.candidate"
    _description = "Election Candidate"
    _order = "election_id, post_id, house_id, number, id"

    election_id = fields.Many2one("otm.election", required=True, ondelete="cascade", index=True)
    post_id = fields.Many2one("otm.election.post", required=True, ondelete="cascade", index=True,
                              domain="[('election_id', '=', election_id)]")
    programme_id = fields.Many2one(related="election_id.programme_id")
    student_id = fields.Many2one("otm.house.student", string="Student", required=True, ondelete="restrict",
                                 domain="[('programme_id', '=', programme_id)] if programme_id else []")
    student_name = fields.Char(related="student_id.name", string="Name", store=True)
    class_name = fields.Char(related="student_id.class_name", string="Class")
    house_id = fields.Many2one(related="student_id.house_id", string="House", store=True)
    number = fields.Integer(string="Ballot No.", help="Serial number shown on the voting machine.")
    symbol = fields.Image(string="Symbol / Logo", max_width=512, max_height=512)
    state = fields.Selection([("approved", "Approved"), ("rejected", "Rejected")],
                             default="approved", required=True)
    vote_count = fields.Integer(string="Votes", compute="_compute_results")
    is_winner = fields.Boolean(string="Winner", compute="_compute_results")
    is_tie = fields.Boolean(string="Tie", compute="_compute_results")

    _student_post_uniq = models.Constraint(
        "unique(post_id, student_id)", "This student is already a candidate for the post.")

    @api.constrains("post_id", "election_id", "student_id")
    def _check_consistency(self):
        for rec in self:
            if rec.post_id.election_id != rec.election_id:
                raise ValidationError(_("Post does not belong to this election."))
            if rec.student_id.programme_id != rec.election_id.programme_id:
                raise ValidationError(_("Student is not part of this election's programme."))
            if rec.post_id.scope == "house" and not rec.student_id.house_id:
                raise ValidationError(_("%s has no house; cannot stand for a house-wise post.",
                                        rec.student_id.name))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("number") and vals.get("post_id"):
                post = self.env["otm.election.post"].browse(vals["post_id"])
                vals["number"] = max(post.candidate_ids.mapped("number") or [0]) + 1
        return super().create(vals_list)

    def unlink(self):
        for rec in self:
            if rec.election_id.state not in ("draft", "nomination"):
                raise UserError(_("Candidates cannot be removed once voting has started. Reject instead."))
        return super().unlink()

    def _compute_results(self):
        self.vote_count = 0
        self.is_winner = False
        self.is_tie = False
        visible = self.filtered(lambda c: c.election_id and c.election_id._results_visible())
        if not visible:
            return
        Vote = self.env["otm.election.vote"].sudo()
        # compute for whole posts so ranking sees every sibling candidate
        posts = visible.mapped("post_id")
        allc = posts.mapped("candidate_ids")
        counts = {c.id: n for c, n in Vote._read_group(
            [("candidate_id", "in", allc.ids)], ["candidate_id"], ["__count"])}
        groups = {}
        for c in allc.filtered(lambda c: c.state == "approved"):
            key = (c.post_id.id, c.house_id.id if c.post_id.scope == "house" else 0)
            groups.setdefault(key, []).append(c)
        win, tie = set(), set()
        for (_pid, _hid), members in groups.items():
            seats = members[0].post_id.seats
            ranked = sorted(members, key=lambda c: -counts.get(c.id, 0))
            for idx, c in enumerate(ranked):
                n = counts.get(c.id, 0)
                if n == 0:
                    continue
                better = sum(1 for o in ranked if counts.get(o.id, 0) > n)
                same = sum(1 for o in ranked if counts.get(o.id, 0) == n)
                if better + same <= seats:
                    win.add(c.id)
                elif better < seats:
                    tie.add(c.id)
        for c in visible:
            c.vote_count = counts.get(c.id, 0)
            c.is_winner = c.id in win
            c.is_tie = c.id in tie
