import hashlib
import hmac
import os
import re

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class OtmElection(models.Model):
    _name = "otm.election"
    _description = "School Election"
    _inherit = ["mail.thread"]
    _order = "id desc"

    name = fields.Char(string="Election", required=True, tracking=True)
    programme_id = fields.Many2one(
        "otm.house.programme", string="Houses Programme", required=True, tracking=True,
        help="Voters are the students of this programme; houses decide house-wise posts.")
    date = fields.Date(string="Polling Date", tracking=True)
    state = fields.Selection(
        [("draft", "Draft"), ("nomination", "Nomination"), ("voting", "Voting"),
         ("closed", "Closed"), ("published", "Result Published")],
        default="draft", required=True, tracking=True, index=True)
    post_ids = fields.One2many("otm.election.post", "election_id", string="Posts")
    candidate_ids = fields.One2many("otm.election.candidate", "election_id", string="Candidates")
    result_ids = fields.One2many("otm.election.candidate", "election_id", string="Result Table")
    booth_ids = fields.One2many("otm.election.booth", "election_id", string="Booths")
    ballot_ids = fields.One2many("otm.election.ballot", "election_id", string="Voter Roll")
    officer_pin = fields.Char(string="Officer PIN", compute="_compute_officer_pin",
                              inverse="_inverse_officer_pin", copy=False,
                              help="4-8 digits. Teachers use it to unlock the booth.")
    officer_pin_hash = fields.Char(copy=False, groups="otm_election.group_election_manager")
    has_pin = fields.Boolean(compute="_compute_has_pin")
    officer_failed = fields.Integer(default=0, copy=False, groups="otm_election.group_election_manager")
    officer_locked_until = fields.Datetime(copy=False, groups="otm_election.group_election_manager")
    officer_url = fields.Char(string="Officer Console Link", compute="_compute_officer_url",
                              help="Open on the officer's laptop/phone to enable voters on the voting tablets.")
    voter_count = fields.Integer(compute="_compute_turnout")
    voted_count = fields.Integer(compute="_compute_turnout")
    turnout = fields.Float(compute="_compute_turnout", string="Turnout %")
    company_id = fields.Many2one("res.company", default=lambda s: s.env.company)

    # ---- PIN -----------------------------------------------------------
    def _compute_officer_pin(self):
        for rec in self:
            rec.officer_pin = False

    def _inverse_officer_pin(self):
        for rec in self:
            pin = rec.officer_pin
            if not pin:
                continue
            if not re.fullmatch(r"\d{4,8}", pin):
                raise ValidationError(_("Officer PIN must be 4 to 8 digits."))
            salt = os.urandom(8).hex()
            dig = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt.encode(), 60000).hex()
            rec.sudo().officer_pin_hash = f"{salt}${dig}"

    @api.depends("officer_pin_hash")
    def _compute_officer_url(self):
        base = (self.env["ir.config_parameter"].sudo().get_param("otm_election.web_url") or "").rstrip("/")
        for rec in self:
            rec.officer_url = f"{base}/booth/officer?e={rec.id}" if rec.id else False

    def _compute_has_pin(self):
        for rec in self:
            rec.has_pin = bool(rec.sudo().officer_pin_hash)

    def _check_pin(self, pin):
        self.ensure_one()
        stored = self.sudo().officer_pin_hash or ""
        if "$" not in stored or not pin:
            return False
        salt, dig = stored.split("$", 1)
        test = hashlib.pbkdf2_hmac("sha256", str(pin).encode(), salt.encode(), 60000).hex()
        return hmac.compare_digest(test, dig)

    # ---- stats ---------------------------------------------------------
    def _compute_turnout(self):
        Ballot = self.env["otm.election.ballot"]
        for rec in self:
            total = Ballot.search_count([("election_id", "=", rec.id)])
            voted = Ballot.search_count([("election_id", "=", rec.id), ("state", "=", "voted")])
            rec.voter_count, rec.voted_count = total, voted
            rec.turnout = (voted * 100.0 / total) if total else 0.0

    # ---- workflow ------------------------------------------------------
    def action_generate_roll(self):
        self.ensure_one()
        if self.state in ("closed", "published"):
            raise UserError(_("The voter roll cannot change after voting has closed."))
        Ballot = self.env["otm.election.ballot"].sudo()
        have = set(Ballot.search([("election_id", "=", self.id)]).mapped("student_id").ids)
        students = self.programme_id.student_ids.filtered(lambda s: s.house_id)
        new = [{"election_id": self.id, "student_id": s.id} for s in students if s.id not in have]
        if new:
            Ballot.create(new)
        skipped = len(self.programme_id.student_ids) - len(students)
        msg = _("%(n)s voters added, %(t)s on the roll.", n=len(new), t=len(have) + len(new))
        if skipped:
            msg += " " + _("%s students without a house were skipped.", skipped)
        return {"type": "ir.actions.client", "tag": "display_notification",
                "params": {"title": _("Voter roll"), "message": msg, "type": "success"}}

    def action_open_nomination(self):
        self.write({"state": "nomination"})

    def _check_ready(self):
        self.ensure_one()
        if not self.has_pin:
            raise UserError(_("Set the Officer PIN first."))
        if not self.post_ids:
            raise UserError(_("Add at least one post."))
        if not self.booth_ids.filtered("active"):
            raise UserError(_("Add at least one booth."))
        if not self.ballot_ids:
            raise UserError(_("Generate the voter roll first."))
        houses = self.programme_id.house_ids
        for post in self.post_ids:
            cands = post.candidate_ids.filtered(lambda c: c.state == "approved")
            if not cands:
                raise UserError(_("Post '%s' has no approved candidates.", post.name))
            if post.scope == "house":
                missing = houses - cands.mapped("house_id")
                if missing:
                    raise UserError(_("Post '%(p)s' has no candidate for: %(h)s",
                                      p=post.name, h=", ".join(missing.mapped("name"))))

    def action_start_voting(self):
        for rec in self:
            rec._check_ready()
            rec.state = "voting"

    def action_close_voting(self):
        for rec in self:
            enabled = rec.ballot_ids.filtered(lambda b: b.state == "enabled").sudo()
            enabled.write({"state": "pending", "booth_id": False})
            rec.booth_ids.sudo().write({"current_ballot_id": False})
            rec.state = "closed"

    def action_reopen_voting(self):
        for rec in self:
            if rec.state != "closed":
                raise UserError(_("Only a closed election can be re-opened."))
            rec.state = "voting"
            rec.message_post(body=_("Voting re-opened."))

    def action_publish(self):
        for rec in self:
            if rec.state != "closed":
                raise UserError(_("Close voting before publishing results."))
            rec.state = "published"

    def action_back_to_draft(self):
        for rec in self:
            if self.env["otm.election.vote"].sudo().search_count([("election_id", "=", rec.id)]):
                raise UserError(_("Votes already exist; cannot go back to draft."))
            rec.state = "draft"

    def action_view_ballots(self):
        self.ensure_one()
        return {"type": "ir.actions.act_window", "name": _("Voter Roll"),
                "res_model": "otm.election.ballot", "view_mode": "list",
                "domain": [("election_id", "=", self.id)]}

    def unlink(self):
        for rec in self:
            if rec.state != "draft":
                raise UserError(_("Only draft elections can be deleted."))
        return super().unlink()

    # ---- results -------------------------------------------------------
    def _results_visible(self):
        self.ensure_one()
        return self.state in ("closed", "published")
