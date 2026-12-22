import random

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class OtmElectionReveal(models.Model):
    """One reveal group = one post (or one house of a house-wise post).
    Stage 0 hidden -> 1 counting animation -> 2..N+1 reveal from last place up to the winner."""
    _name = "otm.election.reveal"
    _description = "Staged Result Reveal"
    _order = "election_id desc, post_id, house_id, id"

    election_id = fields.Many2one("otm.election", required=True, ondelete="cascade", index=True)
    post_id = fields.Many2one("otm.election.post", required=True, ondelete="cascade")
    house_id = fields.Many2one("otm.house", string="House", ondelete="cascade")
    stage = fields.Integer(default=0, readonly=True)
    max_stage = fields.Integer(compute="_compute_max_stage")
    seed = fields.Integer(readonly=True)
    partial_pct = fields.Integer(string="Animation shows (%)", default=75,
                                 help="How much of the (shuffled) votes the counting animation plays before the final reveal.")
    status = fields.Char(compute="_compute_status")

    @api.depends("election_id.candidate_ids.state", "post_id", "house_id")
    def _compute_max_stage(self):
        for rec in self:
            rec.max_stage = 1 + len(rec._candidates())

    @api.depends("stage", "max_stage")
    def _compute_status(self):
        for rec in self:
            if rec.stage == 0:
                rec.status = _("Hidden")
            elif rec.stage == 1:
                rec.status = _("Counting animation")
            elif rec.stage >= rec.max_stage:
                rec.status = _("Winner revealed")
            else:
                rec.status = _("Revealed %(a)s of %(b)s", a=rec.stage - 1, b=rec.max_stage - 1)

    def _candidates(self):
        self.ensure_one()
        c = self.post_id.candidate_ids.filtered(lambda c: c.state == "approved")
        if self.post_id.scope == "house":
            c = c.filtered(lambda c: c.house_id == self.house_id)
        return c.sorted(lambda c: (c.number, c.id))

    # ---- helpers -------------------------------------------------------
    def _vote_list(self):
        """All votes of this group as candidate ids (0 = NOTA, only for school-wide posts)."""
        self.ensure_one()
        cands = self._candidates()
        Vote = self.env["otm.election.vote"].sudo()
        votes = []
        for c in cands:
            n = Vote.search_count([("candidate_id", "=", c.id)])
            votes += [c.id] * n
        if self.post_id.scope != "house":
            nota = Vote.search_count([("post_id", "=", self.post_id.id), ("candidate_id", "=", False)])
            votes += [0] * nota
        return votes

    @staticmethod
    def _lead_changes(seq):
        tally, lead, changes = {}, None, 0
        for v in seq:
            tally[v] = tally.get(v, 0) + 1
            top = max((k for k in tally if k), key=lambda k: tally[k], default=None)
            if top is not None and top != lead:
                if lead is not None:
                    changes += 1
                lead = top
        return changes

    def _pick_seed(self):
        """Random shuffle order for the animation; of 200 random orders keep the most exciting one.
        Every order is a genuine shuffle of the real votes, so the final tally is untouched."""
        self.ensure_one()
        votes = self._vote_list()
        if len(votes) < 4:
            self.seed = random.SystemRandom().randint(1, 2 ** 31 - 1)
            return
        cut = max(1, int(len(votes) * self.partial_pct / 100))
        best, best_seed = -1, 1
        rng = random.SystemRandom()
        for _i in range(200):
            seed = rng.randint(1, 2 ** 31 - 1)
            seq = votes[:]
            random.Random(seed).shuffle(seq)
            score = self._lead_changes(seq[:cut])
            if score > best:
                best, best_seed = score, seed
        self.seed = best_seed

    def _ranked(self):
        """Candidates in REVEAL order (last place first, winner last) with final votes/result."""
        self.ensure_one()
        Res = self.env["otm.election.result"].sudo()
        dom = [("post_id", "=", self.post_id.id)]
        rows = Res.search(dom)
        if self.post_id.scope == "house":
            rows = rows.filtered(lambda r: r.house_id == self.house_id)
        rows = rows.sorted(lambda r: (r.votes, -r.number, -r.candidate_id.id))
        return rows

    def _payload(self):
        self.ensure_one()
        cands = self._candidates()
        out = {
            "id": self.id,
            "post": {"id": self.post_id.id, "name": self.post_id.name, "seats": self.post_id.seats,
                     "scope": self.post_id.scope},
            "house": {"id": self.house_id.id, "name": self.house_id.name, "color": self.house_id.color}
            if self.house_id else None,
            "stage": self.stage, "max_stage": self.max_stage,
            "candidates": [{"id": c.id, "number": c.number, "name": c.student_id.name,
                            "photo": f"/otm/election/img/photo/{c.id}" if c.student_id.photo else "",
                            "house": c.house_id.name or ""} for c in cands],
            "revealed": [], "anim": None,
        }
        if self.stage >= 2:
            ranked = self._ranked()
            for r in ranked[: self.stage - 1]:
                out["revealed"].append({"id": r.candidate_id.id, "votes": r.votes, "rank": r.position,
                                        "result": r.result})
            if self.stage >= self.max_stage and self.post_id.scope != "house":
                out["nota"] = self.post_id.nota_count
        if self.stage == 1:
            votes = self._vote_list()
            random.Random(self.seed).shuffle(votes)
            cut = max(1, int(len(votes) * self.partial_pct / 100)) if votes else 0
            out["anim"] = {"stream": votes[:cut], "shown_pct": self.partial_pct}
        return out

    # ---- actions -------------------------------------------------------
    def _check_manager(self):
        if not self.env.user.has_group("otm_election.group_election_manager"):
            raise UserError(_("Only Election Managers can control the reveal."))

    def action_start(self):
        self._check_manager()
        for rec in self.filtered(lambda r: r.stage == 0):
            if not rec.seed:
                rec._pick_seed()
            rec.stage = 1

    def action_next(self):
        self._check_manager()
        for rec in self:
            if rec.stage == 0:
                rec.action_start()
            elif rec.stage < rec.max_stage:
                rec.stage += 1

    def action_reveal_all(self):
        self._check_manager()
        for rec in self:
            rec.stage = rec.max_stage

    def action_reset(self):
        self._check_manager()
        self.write({"stage": 0, "seed": 0})
        self.mapped("election_id").write({"winners_shown": False})

    all_done = fields.Boolean(compute="_compute_all_done")
    winners_shown = fields.Boolean(related="election_id.winners_shown")

    @api.depends("election_id.reveal_ids.stage", "election_id.reveal_ids.max_stage")
    def _compute_all_done(self):
        for rec in self:
            rec.all_done = all(r.stage >= r.max_stage for r in rec.election_id.reveal_ids)

    def action_show_winners(self):
        self._check_manager()
        self.mapped("election_id").action_show_winners()

    def action_hide_winners(self):
        self._check_manager()
        self.mapped("election_id").write({"winners_shown": False})


class OtmElectionRevealMixin(models.Model):
    _inherit = "otm.election"

    staged_reveal = fields.Boolean(
        string="Staged result reveal", default=True, copy=False,
        help="On Publish, results are NOT shown at once. You reveal them group by group from "
             "Elections > Result Reveal (counting animation, then last place up to the winner).")
    reveal_ids = fields.One2many("otm.election.reveal", "election_id")
    winners_shown = fields.Boolean(
        copy=False, help="Set by 'Show all winners' once every group is revealed. The public result page then "
                         "shows the Congratulations screen and later visitors see the normal full results.")

    def action_show_winners(self):
        for rec in self:
            if not self.env.user.has_group("otm_election.group_election_manager"):
                raise UserError(_("Only election managers can do this."))
            if any(r.stage < r.max_stage for r in rec.reveal_ids):
                raise UserError(_("Reveal every group first, then show all winners."))
            rec.winners_shown = True

    def action_publish(self):
        res = super().action_publish()
        for rec in self.filtered("staged_reveal"):
            rec._create_reveals()
        return res

    def _create_reveals(self):
        self.ensure_one()
        self.reveal_ids.unlink()
        Reveal = self.env["otm.election.reveal"]
        for post in self.post_ids.sorted("sequence"):
            cands = post.candidate_ids.filtered(lambda c: c.state == "approved")
            if not cands:
                continue
            if post.scope == "house":
                for house in cands.mapped("house_id").sorted("id"):
                    Reveal.create({"election_id": self.id, "post_id": post.id, "house_id": house.id})
            else:
                Reveal.create({"election_id": self.id, "post_id": post.id})

    def _reveal_pending(self):
        self.ensure_one()
        return bool(self.staged_reveal and self.reveal_ids and not (self.winners_shown and not self.reveal_ids.filtered(lambda r: r.stage < r.max_stage)))

    def action_open_reveal(self):
        self.ensure_one()
        return {"type": "ir.actions.act_window", "name": _("Result Reveal"), "res_model": "otm.election.reveal",
                "view_mode": "list", "domain": [("election_id", "=", self.id)]}
