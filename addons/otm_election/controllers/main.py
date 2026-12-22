import base64
import hashlib
import hmac
import logging
import time

from odoo import fields, http
from odoo.exceptions import UserError
from odoo.modules import module
from odoo.http import request

_logger = logging.getLogger(__name__)
SESSION_HOURS = 12
MAX_FAILS = 5
LOCK_MINUTES = 5


class ElectionError(Exception):
    def __init__(self, message, status=400, code=None):
        super().__init__(message)
        self.message, self.status, self.code = message, status, code


def _json(data, status=200):
    return request.make_json_response(data, status=status)


def _int(val, default=0):
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


class OtmElectionApi(http.Controller):

    # ---- plumbing ------------------------------------------------------
    def _key_ok(self):
        key = request.env["ir.config_parameter"].sudo().get_param("otm_house_system.api_key")
        if not key:
            return True
        return hmac.compare_digest(request.httprequest.headers.get("X-OTM-Key", ""), key)

    def _run(self, fn):
        if not self._key_ok():
            return _json({"ok": False, "error": "Forbidden"}, 403)
        try:
            return _json(fn())
        except ElectionError as e:
            request.env.cr.rollback()
            return _json({"ok": False, "error": e.message, "code": e.code}, e.status)
        except UserError as e:
            request.env.cr.rollback()
            return _json({"ok": False, "error": str(e)}, 400)
        except Exception:
            request.env.cr.rollback()
            _logger.exception("election api failure")
            return _json({"ok": False, "error": "Something went wrong"}, 500)

    @staticmethod
    def _body():
        try:
            data = request.get_json_data()
        except Exception:
            raise ElectionError("Invalid request") from None
        if not isinstance(data, dict):
            raise ElectionError("Invalid request")
        return data

    def _secret(self):
        return (request.env["ir.config_parameter"].sudo().get_param("database.secret") or "x").encode()

    def _sig(self, booth, exp):
        pin = (booth.election_id.sudo().officer_pin_hash or "")[:12]
        msg = f"{booth.id}:{exp}:{booth.token[:10]}:{pin}".encode()
        return hmac.new(self._secret(), msg, hashlib.sha256).hexdigest()[:40]

    def _make_session(self, booth):
        exp = int(time.time()) + SESSION_HOURS * 3600
        return f"{exp}.{self._sig(booth, exp)}"

    def _check_session(self, booth, token):
        try:
            exp_s, sig = str(token).split(".", 1)
            exp = int(exp_s)
        except ValueError:
            raise ElectionError("Officer session expired", 401, "session") from None
        if exp < time.time() or not hmac.compare_digest(sig, self._sig(booth, exp)):
            raise ElectionError("Officer session expired", 401, "session")

    def _booth(self, token, need_voting=True):
        booth = request.env["otm.election.booth"].sudo().search(
            [("token", "=", str(token or "")[:80]), ("active", "=", True)], limit=1)
        if not booth:
            raise ElectionError("Unknown booth", 404, "booth")
        if need_voting and booth.election_id.state != "voting":
            raise ElectionError("Voting is not open", 409, "not_voting")
        return booth

    # ---- public (website) ----------------------------------------------
    @staticmethod
    def _programme_denied(prog):
        if not prog.exists() or prog.visibility == "hidden":
            return ElectionError("Not found", 404)
        if prog.visibility == "login" and request.env.user._is_public():
            return ElectionError("Login required", 401, "login")
        return None

    @staticmethod
    def _cand_json(c, with_results):
        data = {
            "id": c.id, "number": c.number, "name": c.student_id.name,
            "class_name": c.student_id.class_name or "",
            "house": {"id": c.house_id.id, "name": c.house_id.name, "color": c.house_id.color}
            if c.house_id else None,
            "symbol": f"/otm/election/img/symbol/{c.id}" if c.symbol else "",
            "photo": f"/otm/election/img/photo/{c.id}" if c.student_id.photo else "",
        }
        if with_results:
            data.update({"votes": c.vote_count, "winner": c.is_winner, "tie": c.is_tie})
        return data

    @http.route("/otm/election/api/elections", type="http", auth="public", methods=["GET"], csrf=False)
    def elections(self, **kw):
        def run():
            public = request.env.user._is_public()
            recs = request.env["otm.election"].sudo().search([("state", "!=", "draft"), ("source_election_id", "=", False)], order="id desc")
            out = []
            for e in recs:
                p = e.programme_id
                if p.visibility == "hidden" or (p.visibility == "login" and public):
                    continue
                out.append({"id": e.id, "name": e.name, "state": e.state,
                            "date": str(e.date) if e.date else "", "programme": p.name})
            return {"ok": True, "elections": out}
        return self._run(run)

    @http.route("/otm/election/api/election/<int:election_id>", type="http", auth="public",
                methods=["GET"], csrf=False)
    def election(self, election_id, **kw):
        def run():
            e = request.env["otm.election"].sudo().browse(election_id)
            if not e.exists() or e.state == "draft" or e.source_election_id:
                raise ElectionError("Not found", 404)
            denied = self._programme_denied(e.programme_id)
            if denied:
                raise denied
            reveal = e.state == "published" and e._reveal_pending()
            published = e.state == "published" and not reveal
            posts = []
            for p in e.post_ids.sorted("sequence"):
                cands = p.candidate_ids.filtered(lambda c: c.state == "approved").sorted(
                    lambda c: (c.house_id.id, c.number, c.id))
                item = {"id": p.id, "name": p.name, "scope": p.scope, "seats": p.seats,
                        "candidates": [self._cand_json(c, published) for c in cands]}
                if published:
                    item["nota"] = p.nota_count
                posts.append(item)
            return {"ok": True, "election": {
                "id": e.id, "name": e.name, "state": e.state, "date": str(e.date) if e.date else "",
                "programme": e.programme_id.name, "published": published, "reveal": reveal,
                "turnout": round(e.turnout, 1) if published else None,
                "voters": e.voter_count if published else None,
                "voted": e.voted_count if published else None,
            }, "posts": posts}
        return self._run(run)

    @http.route("/otm/election/api/reveal/<int:election_id>", type="http", auth="public",
                methods=["GET"], csrf=False)
    def reveal(self, election_id, **kw):
        def run():
            e = request.env["otm.election"].sudo().browse(election_id)
            if not e.exists() or e.state != "published" or e.source_election_id or not e.staged_reveal:
                raise ElectionError("Not found", 404)
            denied = self._programme_denied(e.programme_id)
            if denied:
                raise denied
            return {"ok": True, "election": {"id": e.id, "name": e.name}, "winners_shown": bool(e.winners_shown),
                    "groups": [g._payload() for g in e.reveal_ids.sorted(lambda g: (g.post_id.sequence, g.post_id.id, g.id))]}
        return self._run(run)

    @http.route("/otm/election/img/<string:kind>/<int:cid>", type="http", auth="public",
                methods=["GET"], csrf=False)
    def image(self, kind, cid, w=0, **kw):
        cand = request.env["otm.election.candidate"].sudo().browse(cid)
        if kind not in ("symbol", "photo") or not cand.exists() or cand.election_id.state == "draft":
            return request.not_found()
        if self._programme_denied(cand.election_id.programme_id):
            return request.not_found()
        rec, field = (cand, "symbol") if kind == "symbol" else (cand.student_id, "photo")
        if not rec[field]:
            return request.not_found()
        size = min(max(_int(w, 0), 0), 640)
        stream = request.env["ir.binary"]._get_image_stream_from(rec, field, width=size, height=size)
        return stream.get_response(max_age=600)

    # ---- booth ---------------------------------------------------------
    @staticmethod
    def _voter_json(ballot):
        s = ballot.student_id
        return {"ballot_id": ballot.id, "name": s.name, "class_name": s.class_name or "",
                "division": s.division or "", "state": ballot.state,
                "photo": f"/otm/house/img/student/{s.id}" if s.photo else "",
                "house": {"name": s.house_id.name, "color": s.house_id.color} if s.house_id else None}

    def _ballot_payload(self, ballot):
        student = ballot.student_id
        posts = []
        for p in ballot.election_id.post_ids.sorted("sequence"):
            if not p._applies_to(student):
                continue
            posts.append({
                "id": p.id, "name": p.name, "max_choices": p.max_choices,
                "candidates": [self._cand_json(c, False) for c in p._candidates_for(student)],
            })
        return posts

    def _booth_state(self, booth):
        e = booth.election_id
        out = {"ok": True, "election": {"name": e.name, "state": e.state, "is_test": bool(e.source_election_id),
                                        "voters": e.voter_count, "voted": e.voted_count},
               "booth": booth.name, "ballot": None}
        ballot = booth.current_ballot_id
        if ballot and ballot.state == "enabled" and e.state == "voting":
            out["ballot"] = {"voter": self._voter_json(ballot), "posts": self._ballot_payload(ballot)}
        return out

    @http.route("/otm/election/api/booth/state", type="http", auth="public", methods=["POST"], csrf=False)
    def booth_state(self, **kw):
        def run():
            body = self._body()
            return self._booth_state(self._booth(body.get("token"), need_voting=False))
        return self._run(run)

    @http.route("/otm/election/api/booth/unlock", type="http", auth="public", methods=["POST"], csrf=False)
    def booth_unlock(self, **kw):
        def run():
            body = self._body()
            booth = self._booth(body.get("token"))
            now = fields.Datetime.now()
            if booth.locked_until and booth.locked_until > now:
                raise ElectionError("Too many wrong PINs. Try again in a few minutes.", 429, "locked")
            if not booth.election_id._check_pin(str(body.get("pin") or "")):
                fails = booth.failed_attempts + 1
                vals = {"failed_attempts": fails}
                if fails >= MAX_FAILS:
                    vals.update(failed_attempts=0,
                                locked_until=fields.Datetime.add(now, minutes=LOCK_MINUTES))
                booth.write(vals)
                if not module.current_test:
                    request.env.cr.commit()
                raise ElectionError("Wrong PIN", 403, "pin")
            booth.write({"failed_attempts": 0, "locked_until": False})
            return {"ok": True, "session": self._make_session(booth)}
        return self._run(run)

    @http.route("/otm/election/api/booth/search", type="http", auth="public", methods=["POST"], csrf=False)
    def booth_search(self, **kw):
        def run():
            body = self._body()
            booth = self._booth(body.get("token"))
            self._check_session(booth, body.get("session"))
            q = str(body.get("q") or "").strip()[:60]
            if len(q) < 2:
                return {"ok": True, "voters": []}
            Ballot = request.env["otm.election.ballot"].sudo()
            dom = [("election_id", "=", booth.election_id.id), "|", "|",
                   ("student_id.name", "ilike", q), ("student_id.admission_no", "=", q),
                   ("student_id.class_name", "=", q)]
            recs = Ballot.search(dom, limit=12, order="id")
            return {"ok": True, "voters": [dict(self._voter_json(b), online=bool(b.online_hash)) for b in recs]}
        return self._run(run)

    def _lock_ballot(self, ballot):
        ballot.flush_recordset()
        request.env.cr.execute(
            "SELECT state FROM otm_election_ballot WHERE id=%s FOR UPDATE", (ballot.id,))
        ballot.invalidate_recordset()

    def _enable_ballot(self, booth, ballot):
        """Shared by the booth (single-device) and the officer console (two-device) flows."""
        if not ballot.exists() or ballot.election_id != booth.election_id:
            raise ElectionError("Voter not found", 404)
        self._lock_ballot(ballot)
        cur = booth.current_ballot_id
        if cur and cur.state == "enabled" and cur != ballot:
            raise ElectionError("Finish or cancel the current voter first.", 409, "busy")
        if ballot.state == "voted":
            raise ElectionError("This student has already voted.", 409, "voted")
        if ballot.state == "enabled" and ballot.booth_id != booth:
            raise ElectionError("This student is at another booth.", 409, "other_booth")
        ballot.write({"state": "enabled", "booth_id": booth.id})
        booth.current_ballot_id = ballot.id

    @http.route("/otm/election/api/booth/enable", type="http", auth="public", methods=["POST"], csrf=False)
    def booth_enable(self, **kw):
        def run():
            body = self._body()
            booth = self._booth(body.get("token"))
            self._check_session(booth, body.get("session"))
            ballot = request.env["otm.election.ballot"].sudo().browse(_int(body.get("ballot_id")))
            self._enable_ballot(booth, ballot)
            return self._booth_state(booth)
        return self._run(run)

    @http.route("/otm/election/api/booth/cancel", type="http", auth="public", methods=["POST"], csrf=False)
    def booth_cancel(self, **kw):
        def run():
            body = self._body()
            booth = self._booth(body.get("token"), need_voting=False)
            self._check_session(booth, body.get("session"))
            booth.action_release()
            return self._booth_state(booth)
        return self._run(run)

    def _record_votes(self, ballot, selections):
        """Validate a ballot submission and store anonymous votes + mark the voter as voted.
        Caller has locked the ballot row and checked it may vote."""
        student = ballot.student_id
        posts = ballot.election_id.post_ids.filtered(lambda p: p._applies_to(student))
        if not isinstance(selections, list):
            raise ElectionError("Invalid selections")
        chosen = {}
        for item in selections:
            if not isinstance(item, dict):
                raise ElectionError("Invalid selections")
            pid = _int(item.get("post_id"))
            if pid in chosen:
                raise ElectionError("Duplicate post in selections")
            ids = item.get("candidate_ids") or []
            if not isinstance(ids, list):
                raise ElectionError("Invalid selections")
            chosen[pid] = [_int(i) for i in ids]
        if set(chosen) != set(posts.ids):
            raise ElectionError("Every post must be answered (choose a candidate or NOTA).")
        Vote = request.env["otm.election.vote"].sudo()
        vals = []
        for post in posts:
            allowed = post._candidates_for(student)
            ids = chosen[post.id]
            if len(set(ids)) != len(ids) or len(ids) > post.max_choices:
                raise ElectionError(f"Too many choices for {post.name}.")
            if any(i not in allowed.ids for i in ids):
                raise ElectionError(f"Invalid candidate for {post.name}.")
            if ids:
                vals += [{"election_id": post.election_id.id, "post_id": post.id,
                          "candidate_id": i} for i in ids]
            else:
                vals.append({"election_id": post.election_id.id, "post_id": post.id,
                             "candidate_id": False})
        Vote.create(vals)
        ballot.write({"state": "voted", "booth_id": False})
        ballot.election_id.invalidate_recordset(["voted_count", "turnout"])

    @http.route("/otm/election/api/booth/cast", type="http", auth="public", methods=["POST"], csrf=False)
    def booth_cast(self, **kw):
        def run():
            body = self._body()
            booth = self._booth(body.get("token"))
            ballot = booth.current_ballot_id
            if not ballot:
                raise ElectionError("No voter is enabled at this booth.", 409, "no_voter")
            self._lock_ballot(ballot)
            if ballot.state != "enabled" or ballot.booth_id != booth:
                raise ElectionError("This ballot is no longer active.", 409, "inactive")
            self._record_votes(ballot, body.get("selections"))
            booth.current_ballot_id = False
            return {"ok": True, "message": "Vote recorded"}
        return self._run(run)

    # ---- officer console (enable voters on OTHER devices' booths) -------
    def _esig(self, election, exp):
        pin = (election.officer_pin_hash or "")[:12]
        msg = f"E{election.id}:{exp}:{pin}".encode()
        return hmac.new(self._secret(), msg, hashlib.sha256).hexdigest()[:40]

    def _officer_election(self, body, need_session=True):
        e = request.env["otm.election"].sudo().browse(_int(body.get("election_id")))
        if not e.exists() or e.state != "voting":
            raise ElectionError("Voting is not open for this election.", 409, "not_voting")
        if need_session:
            try:
                exp_s, sig = str(body.get("session")).split(".", 1)
                exp = int(exp_s)
            except ValueError:
                raise ElectionError("Officer session expired", 401, "session") from None
            if exp < time.time() or not hmac.compare_digest(sig, self._esig(e, exp)):
                raise ElectionError("Officer session expired", 401, "session")
        return e

    @staticmethod
    def _officer_booths(e):
        out = []
        for b in e.booth_ids.filtered("active").sorted("id"):
            ballot = b.current_ballot_id
            busy = bool(ballot and ballot.state == "enabled")
            out.append({"id": b.id, "name": b.name, "busy": busy,
                        "voter": OtmElectionApi._voter_json(ballot) if busy else None})
        return out

    @http.route("/otm/election/api/officer/login", type="http", auth="public", methods=["POST"], csrf=False)
    def officer_login(self, **kw):
        def run():
            body = self._body()
            e = self._officer_election(body, need_session=False)
            now = fields.Datetime.now()
            if e.officer_locked_until and e.officer_locked_until > now:
                raise ElectionError("Too many wrong PINs. Try again in a few minutes.", 429, "locked")
            if not e._check_pin(str(body.get("pin") or "")):
                fails = e.officer_failed + 1
                vals = {"officer_failed": fails}
                if fails >= MAX_FAILS:
                    vals.update(officer_failed=0, officer_locked_until=fields.Datetime.add(now, minutes=LOCK_MINUTES))
                e.write(vals)
                if not module.current_test:
                    request.env.cr.commit()
                raise ElectionError("Wrong PIN", 403, "pin")
            e.write({"officer_failed": 0, "officer_locked_until": False})
            exp = int(time.time()) + SESSION_HOURS * 3600
            return {"ok": True, "session": f"{exp}.{self._esig(e, exp)}",
                    "election": {"id": e.id, "name": e.name, "is_test": bool(e.source_election_id)}}
        return self._run(run)

    @http.route("/otm/election/api/officer/state", type="http", auth="public", methods=["POST"], csrf=False)
    def officer_state(self, **kw):
        def run():
            e = self._officer_election(self._body())
            return {"ok": True, "election": {"id": e.id, "name": e.name, "voters": e.voter_count,
                                              "voted": e.voted_count, "is_test": bool(e.source_election_id),
                                              "online_open": e.online_open},
                    "booths": self._officer_booths(e)}
        return self._run(run)

    @http.route("/otm/election/api/officer/search", type="http", auth="public", methods=["POST"], csrf=False)
    def officer_search(self, **kw):
        def run():
            body = self._body()
            e = self._officer_election(body)
            q = str(body.get("q") or "").strip()[:60]
            if len(q) < 2:
                return {"ok": True, "voters": []}
            dom = [("election_id", "=", e.id), "|", "|", ("student_id.name", "ilike", q),
                   ("student_id.admission_no", "=", q), ("student_id.class_name", "=", q)]
            recs = request.env["otm.election.ballot"].sudo().search(dom, limit=12, order="id")
            return {"ok": True, "voters": [self._voter_json(b) for b in recs]}
        return self._run(run)

    def _officer_booth(self, e, body):
        booth = request.env["otm.election.booth"].sudo().browse(_int(body.get("booth_id")))
        if not booth.exists() or booth.election_id != e or not booth.active:
            raise ElectionError("Booth not found", 404)
        return booth

    @http.route("/otm/election/api/officer/enable", type="http", auth="public", methods=["POST"], csrf=False)
    def officer_enable(self, **kw):
        def run():
            body = self._body()
            e = self._officer_election(body)
            booth = self._officer_booth(e, body)
            ballot = request.env["otm.election.ballot"].sudo().browse(_int(body.get("ballot_id")))
            self._enable_ballot(booth, ballot)
            return {"ok": True, "booths": self._officer_booths(e),
                    "election": {"voters": e.voter_count, "voted": e.voted_count}}
        return self._run(run)

    @http.route("/otm/election/api/officer/release", type="http", auth="public", methods=["POST"], csrf=False)
    def officer_release(self, **kw):
        def run():
            body = self._body()
            e = self._officer_election(body)
            self._officer_booth(e, body).action_release()
            return {"ok": True, "booths": self._officer_booths(e),
                    "election": {"voters": e.voter_count, "voted": e.voted_count}}
        return self._run(run)

    # ---- online voting (absent students, personal link issued by the officer) ----
    def _online_ballot(self, token):
        h = hashlib.sha256(str(token or "").encode()).hexdigest()
        ballot = request.env["otm.election.ballot"].sudo().search([("online_hash", "=", h)], limit=1)
        if not token or not ballot:
            raise ElectionError("This voting link is not valid.", 404, "invalid")
        e = ballot.election_id
        if ballot.state == "voted":
            raise ElectionError("You have already voted. Thank you.", 409, "voted")
        if e.state != "voting" or not e.online_open:
            raise ElectionError("Online voting is not open right now.", 409, "closed")
        return ballot

    @http.route("/otm/election/api/online/state", type="http", auth="public", methods=["POST"], csrf=False)
    def online_state(self, **kw):
        def run():
            ballot = self._online_ballot(self._body().get("token"))
            e = ballot.election_id
            if ballot.state == "enabled":
                raise ElectionError("Your ballot is active at a booth. Please vote there.", 409, "at_booth")
            return {"ok": True, "election": {"name": e.name, "is_test": bool(e.source_election_id)},
                    "ballot": {"voter": self._voter_json(ballot), "posts": self._ballot_payload(ballot)}}
        return self._run(run)

    @http.route("/otm/election/api/online/cast", type="http", auth="public", methods=["POST"], csrf=False)
    def online_cast(self, **kw):
        def run():
            body = self._body()
            ballot = self._online_ballot(body.get("token"))
            self._lock_ballot(ballot)
            if ballot.state != "pending":
                raise ElectionError("This ballot is no longer available.", 409, "inactive")
            self._record_votes(ballot, body.get("selections"))
            return {"ok": True, "message": "Vote recorded"}
        return self._run(run)

    @http.route("/otm/election/api/officer/online_link", type="http", auth="public", methods=["POST"], csrf=False)
    def officer_online_link(self, **kw):
        def run():
            body = self._body()
            e = self._officer_election(body)
            ballot = request.env["otm.election.ballot"].sudo().browse(_int(body.get("ballot_id")))
            if not ballot.exists() or ballot.election_id != e:
                raise ElectionError("Voter not found", 404)
            if ballot.state != "pending":
                raise ElectionError("Only students who have not voted can get an online link.", 409, ballot.state)
            return {"ok": True, "url": ballot._issue_online_link(), "online_open": e.online_open}
        return self._run(run)

    @http.route("/otm/election/api/officer/online_toggle", type="http", auth="public", methods=["POST"], csrf=False)
    def officer_online_toggle(self, **kw):
        def run():
            body = self._body()
            e = self._officer_election(body)
            e.online_open = bool(body.get("open"))
            return {"ok": True, "online_open": e.online_open}
        return self._run(run)
