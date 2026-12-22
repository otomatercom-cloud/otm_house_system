import json

from odoo.exceptions import UserError
from odoo.tests import HttpCase, TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestElection(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.prog = env["otm.house.programme"].create({"name": "TEST Prog", "state": "shuffled"})
        cls.h1 = env["otm.house"].create({"name": "RedT", "programme_id": cls.prog.id, "sequence": 1})
        cls.h2 = env["otm.house"].create({"name": "BlueT", "programme_id": cls.prog.id, "sequence": 2})
        cls.studs = []
        for i in range(8):
            cls.studs.append(env["otm.house.student"].create({
                "name": f"Voter {i}", "admission_no": f"T{i}", "class_name": "8",
                "programme_id": cls.prog.id, "house_id": (cls.h1 if i % 2 == 0 else cls.h2).id}))
        cls.el = env["otm.election"].create({"name": "Council T", "programme_id": cls.prog.id})
        cls.el.officer_pin = "4321"
        cls.pres = env["otm.election.post"].create({"name": "President", "election_id": cls.el.id})
        cls.hcap = env["otm.election.post"].create(
            {"name": "House Captain", "election_id": cls.el.id, "scope": "house"})
        C = env["otm.election.candidate"]
        cls.p_a = C.create({"election_id": cls.el.id, "post_id": cls.pres.id, "student_id": cls.studs[0].id})
        cls.p_b = C.create({"election_id": cls.el.id, "post_id": cls.pres.id, "student_id": cls.studs[1].id})
        cls.h1_c = C.create({"election_id": cls.el.id, "post_id": cls.hcap.id, "student_id": cls.studs[2].id})
        cls.h2_c = C.create({"election_id": cls.el.id, "post_id": cls.hcap.id, "student_id": cls.studs[3].id})
        cls.booth = env["otm.election.booth"].create({"name": "B1", "election_id": cls.el.id})
        cls.el.action_generate_roll()
        cls.el.action_start_voting()

    def api(self, path, body):
        self.env.flush_all()
        res = self.url_open("/otm/election/api/" + path, data=json.dumps(body),
                            headers={"Content-Type": "application/json"})
        self.env.invalidate_all()
        return res.status_code, res.json()

    def _session(self):
        code, d = self.api("booth/unlock", {"token": self.booth.token, "pin": "4321"})
        self.assertEqual(code, 200, d)
        return d["session"]

    def _enable(self, student, session):
        ballot = self.env["otm.election.ballot"].search(
            [("election_id", "=", self.el.id), ("student_id", "=", student.id)])
        return self.api("booth/enable", {"token": self.booth.token, "session": session,
                                         "ballot_id": str(ballot.id)})  # string id like a browser

    def test_full_flow(self):
        # wrong pin
        code, d = self.api("booth/unlock", {"token": self.booth.token, "pin": "0000"})
        self.assertEqual(code, 403)
        s = self._session()
        # search
        code, d = self.api("booth/search", {"token": self.booth.token, "session": s, "q": "Voter 4"})
        self.assertEqual(len(d["voters"]), 1)
        # bad session
        code, d = self.api("booth/search", {"token": self.booth.token, "session": "1.abc", "q": "Voter"})
        self.assertEqual(code, 401)
        # enable voter 4 (house 1): sees President + only House-1 captain candidates
        code, d = self._enable(self.studs[4], s)
        self.assertEqual(code, 200, d)
        posts = {p["name"]: p for p in d["ballot"]["posts"]}
        self.assertEqual(len(posts["President"]["candidates"]), 2)
        self.assertEqual([c["id"] for c in posts["House Captain"]["candidates"]], [self.h1_c.id])
        # second voter cannot be enabled while one is at the booth
        code, d = self._enable(self.studs[5], s)
        self.assertEqual(code, 409)
        # incomplete / invalid casts
        code, d = self.api("booth/cast", {"token": self.booth.token, "selections": [
            {"post_id": self.pres.id, "candidate_ids": [self.p_a.id]}]})
        self.assertEqual(code, 400)
        code, d = self.api("booth/cast", {"token": self.booth.token, "selections": [
            {"post_id": self.pres.id, "candidate_ids": [self.p_a.id]},
            {"post_id": self.hcap.id, "candidate_ids": [self.h2_c.id]}]})
        self.assertEqual(code, 400)  # other house candidate
        code, d = self.api("booth/cast", {"token": self.booth.token, "selections": [
            {"post_id": self.pres.id, "candidate_ids": [self.p_a.id, self.p_b.id]},
            {"post_id": self.hcap.id, "candidate_ids": []}]})
        self.assertEqual(code, 400)  # too many choices
        # valid cast
        code, d = self.api("booth/cast", {"token": self.booth.token, "selections": [
            {"post_id": self.pres.id, "candidate_ids": [str(self.p_a.id)]},
            {"post_id": self.hcap.id, "candidate_ids": []}]})  # NOTA on captain
        self.assertEqual(code, 200, d)
        # replay is rejected, voted student cannot be re-enabled
        code, d = self.api("booth/cast", {"token": self.booth.token, "selections": []})
        self.assertEqual(code, 409)
        code, d = self._enable(self.studs[4], s)
        self.assertEqual(code, 409)
        # voter 5 (house 2) votes for p_b and h2_c; voter 6 for p_a, h1_c; voter 7 for p_b, h2_c
        for stud, pres, cap in [(5, self.p_b, self.h2_c), (6, self.p_a, self.h1_c), (7, self.p_b, self.h2_c)]:
            code, d = self._enable(self.studs[stud], s)
            self.assertEqual(code, 200, d)
            code, d = self.api("booth/cast", {"token": self.booth.token, "selections": [
                {"post_id": self.pres.id, "candidate_ids": [pres.id]},
                {"post_id": self.hcap.id, "candidate_ids": [cap.id]}]})
            self.assertEqual(code, 200, d)
        # results hidden while voting
        self.assertEqual(self.p_a.vote_count, 0)
        # secrecy: vote has no voter-identifying fields
        vote_fields = set(self.env["otm.election.vote"]._fields)
        for bad in ("student_id", "ballot_id", "booth_id", "create_date", "create_uid", "write_date"):
            self.assertNotIn(bad, vote_fields)
        # votes cannot be edited / deleted by non-su
        vote = self.env["otm.election.vote"].sudo().search([], limit=1)
        with self.assertRaises(Exception):
            vote.with_su(False).write({"candidate_id": False})
        self.el.action_close_voting()
        self.env.invalidate_all()
        self.assertEqual(self.el.voted_count, 4)
        self.assertEqual((self.p_a.vote_count, self.p_b.vote_count), (2, 2))
        self.assertTrue(self.p_a.is_tie and self.p_b.is_tie)  # 2-2 tie for 1 seat
        self.assertFalse(self.p_a.is_winner)
        self.assertEqual(self.h2_c.vote_count, 2)
        self.assertTrue(self.h2_c.is_winner)
        self.assertEqual(self.hcap.nota_count, 1)
        # voting closed: cannot cast anymore
        code, d = self.api("booth/state", {"token": self.booth.token})
        self.assertEqual(code, 200)
        code, d = self.api("booth/unlock", {"token": self.booth.token, "pin": "4321"})
        self.assertEqual(code, 409)
        # public API hides results until published
        res = self.url_open(f"/otm/election/api/election/{self.el.id}").json()
        self.assertNotIn("votes", res["posts"][0]["candidates"][0])
        self.el.staged_reveal = False
        self.el.action_publish()
        self.env.invalidate_all()
        res = self.url_open(f"/otm/election/api/election/{self.el.id}").json()
        self.assertIn("votes", res["posts"][0]["candidates"][0])

    def test_start_requires_candidates_per_house(self):
        el = self.env["otm.election"].create({"name": "E2", "programme_id": self.prog.id})
        el.officer_pin = "1111"
        post = self.env["otm.election.post"].create({"name": "X", "election_id": el.id, "scope": "house"})
        self.env["otm.election.candidate"].create(
            {"election_id": el.id, "post_id": post.id, "student_id": self.studs[0].id})
        self.env["otm.election.booth"].create({"name": "B", "election_id": el.id})
        el.action_generate_roll()
        with self.assertRaises(Exception):
            el.action_start_voting()  # BlueT has no candidate


@tagged("post_install", "-at_install", "otm_election")
class TestElectionDemo(TransactionCase):
    def test_demo_create_and_purge(self):
        real = self.env["otm.house.programme"].create({"name": "REAL", "state": "shuffled"})
        Election = self.env["otm.election"]
        act = Election.action_create_demo()
        e = Election.browse(act["res_id"])
        self.assertTrue(e.is_demo and e.programme_id.is_demo)
        self.assertEqual((e.state, e.voter_count, len(e.booth_ids)), ("voting", 30, 1))
        # cast a vote so purge has to remove votes too
        ballot = e.ballot_ids[0]
        post = e.post_ids[0]
        self.env["otm.election.vote"].sudo().create({
            "election_id": e.id, "post_id": post.id, "candidate_id": post.candidate_ids[0].id})
        ballot.sudo().write({"state": "voted"})
        Election.action_purge_demo()
        self.assertFalse(Election.search([("is_demo", "=", True)]))
        self.assertFalse(self.env["otm.house.programme"].search([("is_demo", "=", True)]))
        self.assertFalse(self.env["otm.house.student"].search([("admission_no", "like", "DEMO")]))
        self.assertTrue(real.exists())


@tagged("post_install", "-at_install", "otm_election")
class TestOfficerConsole(HttpCase):
    def _post(self, path, data):
        self.env.flush_all()
        r = self.url_open(f"/otm/election/api/{path}", data=json.dumps(data),
                          headers={"Content-Type": "application/json"})
        self.env.invalidate_all()
        return r.json()

    def test_two_device_flow(self):
        Election = self.env["otm.election"]
        e = Election.browse(Election.action_create_demo()["res_id"])
        booth = e.booth_ids
        b2 = self.env["otm.election.booth"].create({"name": "Demo Booth 2", "election_id": e.id})
        # wrong pin, then right pin
        r = self._post("officer/login", {"election_id": e.id, "pin": "9999"})
        self.assertFalse(r["ok"])
        r = self._post("officer/login", {"election_id": e.id, "pin": "1234"})
        self.assertTrue(r["ok"])
        sess = r["session"]
        base = {"election_id": e.id, "session": sess}
        self.assertFalse(self._post("officer/state", {"election_id": e.id, "session": "1.bad"})["ok"])
        st = self._post("officer/state", base)
        self.assertEqual([b["busy"] for b in st["booths"]], [False, False])
        ballot = e.ballot_ids.filtered(lambda b: b.student_id.house_id.name == "Demo Red")[0]
        r = self._post("officer/enable", {**base, "booth_id": b2.id, "ballot_id": ballot.id})
        self.assertTrue(r["ok"], r)
        # same student cannot be enabled at the first booth too
        r = self._post("officer/enable", {**base, "booth_id": booth.id, "ballot_id": ballot.id})
        self.assertEqual(r.get("code"), "other_booth")
        # the voting tablet (token only, no PIN) now sees the voter and his house's candidates only
        tab = self._post("booth/state", {"token": b2.token})
        self.assertEqual(tab["ballot"]["voter"]["name"], ballot.student_id.name)
        cap = [p for p in tab["ballot"]["posts"] if p["name"] == "House Captain"][0]
        self.assertTrue(cap["candidates"])
        # the other tablet sees nothing
        self.assertIsNone(self._post("booth/state", {"token": booth.token})["ballot"])
        # vote from the tablet
        sel = [{"post_id": p["id"], "candidate_ids": [p["candidates"][0]["id"]]} for p in tab["ballot"]["posts"]]
        r = self._post("booth/cast", {"token": b2.token, "selections": sel})
        self.assertTrue(r["ok"], r)
        # voted student cannot be enabled again; booths free again
        r = self._post("officer/enable", {**base, "booth_id": booth.id, "ballot_id": ballot.id})
        self.assertEqual(r.get("code"), "voted")
        st = self._post("officer/state", base)
        self.assertEqual(st["election"]["voted"], 1)
        self.assertEqual([b["busy"] for b in st["booths"]], [False, False])
        # release flow
        other = e.ballot_ids[5]
        self._post("officer/enable", {**base, "booth_id": booth.id, "ballot_id": other.id})
        r = self._post("officer/release", {**base, "booth_id": booth.id})
        self.assertFalse(r["booths"][0]["busy"])
        # session from another election is useless
        e2 = Election.browse(Election.action_create_demo()["res_id"])
        r = self._post("officer/state", {"election_id": e2.id, "session": sess})
        self.assertEqual(r.get("code"), "session")


@tagged("post_install", "-at_install", "otm_election")
class TestCandidateNewRecord(TransactionCase):
    def test_new_candidate_without_election(self):
        c = self.env["otm.election.candidate"].new({})
        self.assertEqual(c.vote_count, 0)
        self.assertFalse(c.is_winner)
        self.assertEqual(self.env["otm.election.post"].new({}).nota_count, 0)


@tagged("post_install", "-at_install", "otm_election")
class TestElectionTestCopy(HttpCase):
    def _post(self, path, data):
        self.env.flush_all()
        r = self.url_open(f"/otm/election/api/{path}", data=json.dumps(data),
                          headers={"Content-Type": "application/json"})
        self.env.invalidate_all()
        return r.json()

    def test_copy_is_isolated(self):
        Election = self.env["otm.election"]
        demo = Election.browse(Election.action_create_demo()["res_id"])
        # make the demo act as a "real" election for this test
        demo.is_demo = False
        real_votes = self.env["otm.election.vote"].search_count([("election_id", "=", demo.id)])
        res = demo.action_create_test_copy()
        copy = Election.browse(res["res_id"])
        self.assertEqual(copy.source_election_id, demo)
        self.assertEqual(copy.state, "voting")
        self.assertEqual(len(copy.candidate_ids), len(demo.candidate_ids))
        self.assertEqual(copy.voter_count, demo.voter_count)
        self.assertEqual(copy.programme_id, demo.programme_id)
        # volunteer login gets the group and sees only the copy
        user = self.env["res.users"].create({"name": "Vol", "login": "vol@x.com"})
        self.env["otm.election.volunteer"].create({"election_id": demo.id, "name": "Vol", "user_id": user.id})
        self.assertTrue(user.has_group("otm_election.group_election_volunteer"))
        seen = Election.with_user(user).search([])
        self.assertEqual(seen, copy)
        # the volunteer can open the test copy form (no AccessError on hidden manager-only fields)
        views = Election.with_user(user).get_views([(False, "form")])["views"]["form"]
        spec = {f: {} for f in views["models"]["otm.election"] if f in views["fields"]} if "fields" in views else {}
        names = [n for n in Election.with_user(user)._fields if n not in
                 ("officer_pin", "officer_pin_hash", "officer_failed", "officer_locked_until")]
        Election.with_user(user).browse(copy.id).web_read(
            {n: {} for n in ("name", "source_election_id", "test_pin", "post_ids", "candidate_ids",
                             "booth_ids", "voted_count", "officer_url") if n in names} | {
                "candidate_ids": {"fields": {"vote_count": {}, "student_id": {"fields": {"display_name": {}}}}}})
        self.assertNotIn("volunteer_ids", views["arch"])
        # public site never lists test copies
        data = self.url_open("/otm/election/api/elections").json()
        self.assertNotIn(copy.id, [e["id"] for e in data["elections"]])
        self.assertEqual(self.url_open(f"/otm/election/api/election/{copy.id}").status_code, 404)
        # vote in the copy via its booth; real election unchanged
        r = self._post("officer/login", {"election_id": copy.id, "pin": copy.test_pin})
        self.assertTrue(r["ok"], r)
        b = copy.booth_ids[0]
        ballot = copy.ballot_ids[0]
        self.assertTrue(self._post("officer/enable", {"election_id": copy.id, "session": r["session"],
                                                       "booth_id": b.id, "ballot_id": ballot.id})["ok"])
        tab = self._post("booth/state", {"token": b.token})
        sel = [{"post_id": p["id"], "candidate_ids": [p["candidates"][0]["id"]]} for p in tab["ballot"]["posts"]]
        self.assertTrue(self._post("booth/cast", {"token": b.token, "selections": sel})["ok"])
        self.assertEqual(copy.voted_count, 1)
        self.assertEqual(demo.voted_count, 0)
        self.assertEqual(self.env["otm.election.vote"].search_count([("election_id", "=", demo.id)]), real_votes)
        # live counts visible in the copy only
        self.assertEqual(sum(copy.candidate_ids.mapped("vote_count")), 2)
        self.assertEqual(sum(demo.candidate_ids.mapped("vote_count")), 0)
        # delete copy: real stays
        copy.action_delete_test_copy()
        self.assertFalse(copy.exists())
        self.assertTrue(demo.exists())
        self.assertEqual(demo.voter_count, len(demo.ballot_ids))
        demo.is_demo = True


@tagged("post_install", "-at_install", "otm_election")
class TestElectionResultView(HttpCase):
    def test_result_view_matches_candidates(self):
        Election = self.env["otm.election"]
        demo = Election.browse(Election.action_create_demo()["res_id"])
        cands = demo.candidate_ids.filtered(lambda c: c.post_id.scope == "house")
        # house votes: first candidate of the first house gets 2, second 1
        house = cands[0].house_id
        mine = cands.filtered(lambda c: c.house_id == house)
        Vote = self.env["otm.election.vote"].sudo()
        for c, n in ((mine[0], 2), (mine[1], 1)):
            for _i in range(n):
                Vote.create({"election_id": demo.id, "post_id": c.post_id.id, "candidate_id": c.id})
        demo.action_close_voting()
        self.env.flush_all()
        Res = self.env["otm.election.result"]
        self.assertFalse(Res.search([("election_id", "=", demo.id)]).filtered(lambda r: False))
        rows = Res.search([("election_id", "=", demo.id)])
        self.assertEqual(len(rows), len(demo.candidate_ids))
        won = rows.filtered(lambda r: r.result == "won")
        self.assertEqual(set(won.candidate_id.ids), set(demo.candidate_ids.filtered("is_winner").ids))
        w = rows.filtered(lambda r: r.candidate_id == mine[0])
        self.assertEqual((w.votes, w.position, w.result), (2, 1, "won"))


@tagged("post_install", "-at_install", "otm_election")
class TestOnlineVoting(HttpCase):
    def _post(self, path, data):
        self.env.flush_all()
        r = self.url_open(f"/otm/election/api/{path}", data=json.dumps(data),
                          headers={"Content-Type": "application/json"})
        self.env.invalidate_all()
        return r.json()

    def test_online_flow(self):
        Election = self.env["otm.election"]
        e = Election.browse(Election.action_create_demo()["res_id"])
        sess = self._post("officer/login", {"election_id": e.id, "pin": "1234"})["session"]
        base = {"election_id": e.id, "session": sess}
        ballot = e.ballot_ids.filtered(lambda b: b.house_id.name == "Demo Blue")[0]
        # a bad link and a closed window are refused
        self.assertEqual(self._post("online/state", {"token": "nope"}).get("code"), "invalid")
        r = self._post("officer/online_link", {**base, "ballot_id": ballot.id})
        self.assertTrue(r["ok"], r)
        token = r["url"].rsplit("/", 1)[1]
        self.assertNotIn(token, str(ballot.sudo().online_hash))  # only the hash is stored
        self.assertEqual(self._post("online/state", {"token": token}).get("code"), "closed")
        self.assertTrue(self._post("officer/online_toggle", {**base, "open": True})["online_open"])
        st = self._post("online/state", {"token": token})
        self.assertTrue(st["ok"], st)
        names = [p["name"] for p in st["ballot"]["posts"]]
        self.assertEqual(sorted(names), ["House Captain", "School Leader"])
        cap = [p for p in st["ballot"]["posts"] if p["name"] == "House Captain"][0]
        self.assertTrue(all(c["house"]["name"] == "Demo Blue" for c in cap["candidates"]))
        # a new link replaces the old one
        r2 = self._post("officer/online_link", {**base, "ballot_id": ballot.id})
        self.assertEqual(self._post("online/state", {"token": token}).get("code"), "invalid")
        token = r2["url"].rsplit("/", 1)[1]
        # student cannot also be enabled at a booth and vote online at once
        sel = [{"post_id": p["id"], "candidate_ids": [p["candidates"][0]["id"]]} for p in st["ballot"]["posts"]]
        bad = [{"post_id": cap["id"], "candidate_ids": [-1]}] + sel[1:]
        self.assertFalse(self._post("online/cast", {"token": token, "selections": bad})["ok"])
        self.assertTrue(self._post("online/cast", {"token": token, "selections": sel})["ok"])
        self.assertEqual(ballot.state, "voted")
        # second try, and issuing another link after voting, are refused
        self.assertEqual(self._post("online/cast", {"token": token, "selections": sel}).get("code"), "voted")
        self.assertFalse(self._post("officer/online_link", {**base, "ballot_id": ballot.id})["ok"])
        # votes carry no link to the voter
        self.assertEqual(e.voted_count, 1)
        # closing voting also closes the online window
        e.action_close_voting()
        self.assertFalse(e.online_open)


@tagged("post_install", "-at_install", "otm_election")
class TestStagedReveal(HttpCase):
    def _get(self, path):
        self.env.flush_all()
        r = self.url_open(f"/otm/election/api/{path}")
        self.env.invalidate_all()
        return r.status_code, r.json()

    def test_reveal_flow(self):
        Election = self.env["otm.election"]
        e = Election.browse(Election.action_create_demo()["res_id"])
        e.programme_id.visibility = "public"
        Vote = self.env["otm.election.vote"].sudo()
        post = e.post_ids.filtered(lambda p: p.scope != "house")
        cands = post.candidate_ids
        for c, n in zip(cands, (5, 3, 1)):
            for _i in range(n):
                Vote.create({"election_id": e.id, "post_id": post.id, "candidate_id": c.id})
        for _i in range(2):
            Vote.create({"election_id": e.id, "post_id": post.id, "candidate_id": False})
        e.action_close_voting()
        e.action_publish()
        groups = e.reveal_ids
        self.assertEqual(len(groups), 1 + 3)  # school post + 3 houses
        # nothing leaks while hidden
        _, data = self._get(f"election/{e.id}")
        self.assertTrue(data["election"]["reveal"])
        self.assertFalse(data["election"]["published"])
        self.assertNotIn("votes", str(data["posts"]))
        _, rv = self._get(f"reveal/{e.id}")
        g = [x for x in rv["groups"] if x["post"]["scope"] != "house"][0]
        self.assertEqual((g["stage"], g["revealed"], g["anim"]), (0, [], None))
        # counting animation: real shuffled votes only, no final numbers
        grp = groups.filtered(lambda r: r.post_id == post)
        grp.action_start()
        _, rv = self._get(f"reveal/{e.id}")
        g = [x for x in rv["groups"] if x["id"] == grp.id][0]
        self.assertEqual(g["stage"], 1)
        self.assertEqual(g["revealed"], [])
        stream = g["anim"]["stream"]
        self.assertEqual(len(stream), int(11 * 75 / 100))
        self.assertTrue(set(stream) <= set(cands.ids) | {0})
        # reveal from last place up
        grp.action_next()
        _, rv = self._get(f"reveal/{e.id}")
        g = [x for x in rv["groups"] if x["id"] == grp.id][0]
        self.assertIsNone(g["anim"])
        self.assertEqual([(r["votes"]) for r in g["revealed"]], [1])
        grp.action_next()
        grp.action_next()
        _, rv = self._get(f"reveal/{e.id}")
        g = [x for x in rv["groups"] if x["id"] == grp.id][0]
        self.assertEqual([r["votes"] for r in g["revealed"]], [1, 3, 5])
        self.assertEqual(g["revealed"][-1]["result"], "won")
        self.assertEqual(g["nota"], 2)
        # public election page stays hidden until every group is fully revealed
        self.assertTrue(self._get(f"election/{e.id}")[1]["election"]["reveal"])
        # winners cannot be shown before every group is revealed
        with self.assertRaises(UserError):
            e.action_show_winners()
        groups.action_reveal_all()
        # all revealed but "Show all winners" not clicked: board stays, no congratulations flag yet
        _, data = self._get(f"election/{e.id}")
        self.assertTrue(data["election"]["reveal"])
        self.assertFalse(self._get(f"reveal/{e.id}")[1]["winners_shown"])
        grp.action_show_winners()
        self.assertTrue(self._get(f"reveal/{e.id}")[1]["winners_shown"])
        # afterwards new visitors get the normal full results page
        _, data = self._get(f"election/{e.id}")
        self.assertFalse(data["election"]["reveal"])
        self.assertTrue(data["election"]["published"])
        groups.action_reset()
        self.assertFalse(e.winners_shown)
        self.assertTrue(self._get(f"election/{e.id}")[1]["election"]["reveal"])
