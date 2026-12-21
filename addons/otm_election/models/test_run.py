import secrets

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class OtmElectionVolunteer(models.Model):
    _name = "otm.election.volunteer"
    _description = "Election Test Volunteer"
    _order = "name"

    election_id = fields.Many2one("otm.election", required=True, ondelete="cascade", index=True)
    name = fields.Char(required=True)
    phone = fields.Char()
    user_id = fields.Many2one("res.users", string="Odoo Login",
                              help="Optional. A linked user gets read-only access to the TEST copies (live test results).")
    note = fields.Char()

    @api.model_create_multi
    def create(self, vals_list):
        recs = super().create(vals_list)
        recs._grant_group()
        return recs

    def write(self, vals):
        res = super().write(vals)
        if "user_id" in vals:
            self._grant_group()
        return res

    def _grant_group(self):
        grp = self.env.ref("otm_election.group_election_volunteer")
        for user in self.sudo().mapped("user_id"):
            if grp not in user.group_ids:
                user.group_ids = [(4, grp.id)]


class OtmElectionTestRun(models.Model):
    _inherit = "otm.election"

    source_election_id = fields.Many2one("otm.election", string="Test copy of", readonly=True,
                                         copy=False, ondelete="restrict", index=True)
    test_election_ids = fields.One2many("otm.election", "source_election_id", string="Test Copies")
    test_count = fields.Integer(compute="_compute_test_count")
    test_pin = fields.Char(string="Test PIN", readonly=True, copy=False,
                           help="Shown only on test copies, so volunteers can be given the PIN.")
    online_open = fields.Boolean(string="Online voting open", copy=False,
                                 help="When on, students given a personal link by the officer can vote from their own device.")
    volunteer_ids = fields.One2many("otm.election.volunteer", "election_id", string="Volunteers", copy=False)

    @api.depends("test_election_ids")
    def _compute_test_count(self):
        for rec in self:
            rec.test_count = len(rec.test_election_ids)

    def unlink(self):
        # deleting a real election removes its test copies (and their test votes) first
        copies = self.mapped("test_election_ids")
        if copies:
            copies.unlink()
        return super().unlink()

    def _results_visible(self):
        self.ensure_one()
        # test copies show live counts so volunteers can verify; real elections stay secret until closed
        return bool(self.source_election_id) or super()._results_visible()

    def action_create_test_copy(self):
        """Copy posts, approved candidates, real voter roll and booths into a separate TEST election."""
        self.ensure_one()
        if not self.env.user.has_group("otm_election.group_election_manager"):
            raise UserError(_("Only Election Managers can create a test copy."))
        if self.source_election_id:
            raise UserError(_("This is already a test copy."))
        if not self.post_ids:
            raise UserError(_("Add posts and candidates first, then create the test copy."))
        env = self.env
        pin = "".join(secrets.choice("0123456789") for _i in range(4))
        copy = env["otm.election"].create({
            "name": f"TEST - {self.name}", "programme_id": self.programme_id.id, "date": fields.Date.today(),
            "is_demo": True, "source_election_id": self.id, "officer_pin": pin,
        })
        copy.sudo().test_pin = pin
        Post, Cand = env["otm.election.post"], env["otm.election.candidate"]
        pmap = {}
        for p in self.post_ids:
            pmap[p.id] = Post.create({
                "name": p.name, "election_id": copy.id, "scope": p.scope, "seats": p.seats,
                "max_choices": p.max_choices, "sequence": p.sequence}).id
        for c in self.candidate_ids.filtered(lambda c: c.state == "approved"):
            Cand.create({"election_id": copy.id, "post_id": pmap[c.post_id.id], "student_id": c.student_id.id,
                         "number": c.number, "symbol": c.symbol})
        copy.action_generate_roll()
        for b in (self.booth_ids.filtered("active") or [None]):
            env["otm.election.booth"].create({
                "name": f"Test {b.name}" if b else "Test Booth 1", "election_id": copy.id})
        copy.action_start_voting()
        copy.message_post(body=_(
            "TEST copy of '%(n)s'. Real students and candidates, but votes here never touch the real election. "
            "Officer PIN = %(p)s. Delete it from this form when testing is done.", n=self.name, p=pin))
        return {"type": "ir.actions.act_window", "res_model": "otm.election", "res_id": copy.id,
                "view_mode": "form", "target": "current"}

    def action_view_test_copies(self):
        self.ensure_one()
        return {"type": "ir.actions.act_window", "name": _("Test Copies"), "res_model": "otm.election",
                "view_mode": "list,form", "domain": [("source_election_id", "=", self.id)]}

    def action_delete_test_copy(self):
        self.ensure_one()
        if not self.source_election_id:
            raise UserError(_("Only test copies can be deleted here."))
        src = self.source_election_id
        self.unlink()
        return {"type": "ir.actions.act_window", "res_model": "otm.election", "res_id": src.id,
                "view_mode": "form", "target": "current"}

    def action_close_voting(self):
        self.write({"online_open": False})
        return super().action_close_voting()

    def action_open_online(self):
        for rec in self:
            if rec.state != "voting":
                raise UserError(_("Start voting first."))
            rec.online_open = True

    def action_close_online(self):
        self.write({"online_open": False})
