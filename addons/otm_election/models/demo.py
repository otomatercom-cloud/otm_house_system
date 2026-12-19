from odoo import _, api, fields, models
from odoo.exceptions import UserError

DEMO_PIN = "1234"
HOUSES = [("Demo Red", "#dc2626"), ("Demo Blue", "#1d4ed8"), ("Demo Green", "#16a34a")]
FIRST = ["Aarav", "Diya", "Kiran", "Meera", "Rohan", "Anu", "Vishnu", "Nila", "Arjun", "Sara"]


class OtmHouseProgramme(models.Model):
    _inherit = "otm.house.programme"

    is_demo = fields.Boolean(string="Demo data", readonly=True, copy=False)


class OtmElectionDemo(models.Model):
    _inherit = "otm.election"

    is_demo = fields.Boolean(string="Demo data", readonly=True, copy=False)

    def unlink(self):
        # demo elections may be deleted in any state; real ones only in draft
        demo = self.filtered("is_demo")
        rest = self - demo
        if demo:
            self.env["otm.election.vote"].sudo().search([("election_id", "in", demo.ids)]).unlink()
            models.Model.unlink(demo.sudo())
        return super(OtmElectionDemo, rest).unlink() if rest else True

    @api.model
    def action_create_demo(self):
        """Complete test election on separate demo data (never touches real houses/students)."""
        if not self.env.user.has_group("otm_election.group_election_manager"):
            raise UserError(_("Only Election Managers can create demo data."))
        env = self.env
        prog = env["otm.house.programme"].create({
            "name": "DEMO - Voting Test", "state": "shuffled", "visibility": "hidden", "is_demo": True})
        houses = env["otm.house"].create([
            {"name": n, "color": c, "programme_id": prog.id, "sequence": i}
            for i, (n, c) in enumerate(HOUSES)])
        students = env["otm.house.student"]
        for hi, house in enumerate(houses):
            for k in range(10):
                students |= env["otm.house.student"].create({
                    "name": f"{FIRST[k]} {house.name.split()[1]}", "admission_no": f"DEMO{hi}{k:02d}",
                    "programme_id": prog.id, "house_id": house.id,
                    "class_name": "Demo Class A" if k % 2 else "Demo Class B",
                    "gender": "male" if k % 2 else "female"})
        election = env["otm.election"].create({
            "name": "DEMO Election", "programme_id": prog.id, "is_demo": True,
            "date": fields.Date.today(), "officer_pin": DEMO_PIN})
        Post = env["otm.election.post"]
        leader = Post.create({"name": "School Leader", "election_id": election.id, "scope": "school"})
        captain = Post.create({"name": "House Captain", "election_id": election.id, "scope": "house"})
        Cand = env["otm.election.candidate"]
        for house in houses:  # one school-leader candidate per house
            Cand.create({"election_id": election.id, "post_id": leader.id, "student_id": house.student_ids[0].id})
            for s in house.student_ids[1:3]:  # two captain candidates per house
                Cand.create({"election_id": election.id, "post_id": captain.id, "student_id": s.id})
        election.action_generate_roll()
        env["otm.election.booth"].create({"name": "Demo Booth 1", "election_id": election.id})
        election.action_start_voting()
        election.message_post(body=_(
            "Demo election created: 30 demo students in 3 demo houses. Officer PIN = %s. "
            "Open Booths to get the booth link. Delete everything with 'Delete Demo Data'.", DEMO_PIN))
        return {"type": "ir.actions.act_window", "res_model": "otm.election", "res_id": election.id,
                "view_mode": "form", "target": "current"}

    def action_delete_demo(self):
        self.env["otm.election"].action_purge_demo()
        return {"type": "ir.actions.client", "tag": "soft_reload"}

    @api.model
    def action_purge_demo(self):
        """Delete ALL demo elections and demo programmes (houses/students cascade). Real data is untouched."""
        if not self.env.user.has_group("otm_election.group_election_manager"):
            raise UserError(_("Only Election Managers can delete demo data."))
        env = self.env
        elections = env["otm.election"].sudo().search([("is_demo", "=", True)])
        progs = env["otm.house.programme"].sudo().search([("is_demo", "=", True)])
        # safety: a demo election must never point at a real programme
        elections = elections.filtered(lambda e: e.programme_id.is_demo)
        n = len(elections)
        elections.unlink()
        progs.unlink()
        return {"type": "ir.actions.client", "tag": "display_notification",
                "params": {"title": _("Demo data deleted"), "type": "success",
                           "message": _("%(e)s demo election(s) and %(p)s demo programme(s) removed.", e=n, p=len(progs))}}
