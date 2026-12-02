import hmac
import logging

from odoo import http
from odoo.http import request

from ..models.event import to_local

_logger = logging.getLogger(__name__)


def _json(data, status=200):
    return request.make_json_response(data, status=status)


class OtmHouseEventsApi(http.Controller):
    """Read-only public API for events, results and the house leaderboard."""

    def _key_ok(self):
        key = request.env["ir.config_parameter"].sudo().get_param("otm_house_system.api_key")
        if not key:
            return True
        return hmac.compare_digest(request.httprequest.headers.get("X-OTM-Key", ""), key)

    def _programme(self, programme_id):
        """(programme, error_tuple)"""
        prog = request.env["otm.house.programme"].sudo().browse(programme_id)
        if not prog.exists() or prog.visibility == "hidden" or prog.state == "draft":
            return None, ({"ok": False, "error": "Not found"}, 404)
        if prog.visibility == "login" and request.env.user._is_public():
            return None, ({"ok": False, "error": "Login required", "code": "login"}, 401)
        return prog, None

    @staticmethod
    def _house_brief(h):
        return {"id": h.id, "name": h.name, "color": h.color or "#1d4ed8",
                "logo": f"/otm/house/img/house/{h.id}" if h.logo else ""}

    def _entry_vals(self, e, show_photos):
        return {
            "id": e.id, "name": e.entry_name, "house": self._house_brief(e.house_id) if e.house_id else None,
            "attended": e.attended, "position": e.position or "", "points": e.points,
            "students": [{"id": s.id, "name": s.name, "class_name": s.class_name or "",
                          "photo": f"/otm/house/img/student/{s.id}" if (show_photos and s.photo) else ""}
                         for s in e.student_ids],
        }

    def _event_vals(self, ev, detail=False):
        env = request.env
        start = to_local(env, ev.start_datetime)
        end = to_local(env, ev.end_datetime)
        done = ev.state == "completed"
        vals = {
            "id": ev.id, "name": ev.name, "state": ev.state,
            "category": ev.category_id.name or "", "emoji": ev.category_id.emoji or "",
            "venue": ev.venue or "", "type": ev.participation_type,
            "date": start.strftime("%Y-%m-%d") if start else "",
            "start": start.strftime("%H:%M") if start else "",
            "end": end.strftime("%H:%M") if end else "",
            "entry_count": len(ev.entry_ids),
            "points": [ev.points_first, ev.points_second, ev.points_third],
            "winners": [{"name": e.entry_name, "house": self._house_brief(e.house_id)}
                        for e in ev.entry_ids.filtered(lambda e: e.position == "1")] if done else [],
        }
        if detail:
            show = ev.programme_id.show_photos
            vals["description"] = ev.description or ""
            vals["participation_points"] = ev.participation_points
            vals["entries"] = [self._entry_vals(e, show) for e in ev.entry_ids.sorted(
                lambda e: (e.position or "9", e.house_id.sequence, e.id))]
        return vals

    def _guard(self, programme_id):
        if not self._key_ok():
            return None, _json({"ok": False, "error": "Forbidden"}, 403)
        prog, err = self._programme(programme_id)
        if err:
            return None, _json(*err)
        return prog, None

    @http.route("/otm/house/api/events/<int:programme_id>", type="http", auth="public",
                methods=["GET"], csrf=False)
    def events(self, programme_id, **kw):
        prog, err = self._guard(programme_id)
        if err:
            return err
        evs = prog.event_ids.filtered(lambda e: e.state != "cancelled").sorted(
            lambda e: (e.start_datetime or e.create_date, e.sequence, e.id))
        return _json({
            "ok": True, "programme": {"id": prog.id, "name": prog.name},
            "categories": sorted({e.category_id.name for e in evs if e.category_id}),
            "events": [self._event_vals(e) for e in evs],
        })

    @http.route("/otm/house/api/event/<int:event_id>", type="http", auth="public",
                methods=["GET"], csrf=False)
    def event(self, event_id, **kw):
        ev = request.env["otm.house.event"].sudo().browse(event_id)
        if not ev.exists() or ev.state == "cancelled":
            return _json({"ok": False, "error": "Not found"}, 404)
        prog, err = self._guard(ev.programme_id.id)
        if err:
            return err
        return _json({"ok": True, "event": self._event_vals(ev, detail=True),
                      "programme": {"id": prog.id, "name": prog.name}})

    @http.route("/otm/house/api/leaderboard/<int:programme_id>", type="http", auth="public",
                methods=["GET"], csrf=False)
    def leaderboard(self, programme_id, **kw):
        prog, err = self._guard(programme_id)
        if err:
            return err
        rows = prog._leaderboard()
        recent = prog.event_ids.filtered(lambda e: e.state == "completed").sorted(
            lambda e: (e.write_date, e.id), reverse=True)[:6]
        return _json({
            "ok": True, "programme": {"id": prog.id, "name": prog.name},
            "events_total": len([e for e in prog.event_ids if e.state != "cancelled"]),
            "events_done": prog.completed_event_count,
            "houses": [{**self._house_brief(r["house"]), "rank": r["rank"], "points": r["points"],
                        "gold": r["gold"], "silver": r["silver"], "bronze": r["bronze"],
                        "by_category": r["by_category"]} for r in rows],
            "recent": [self._event_vals(e) for e in recent],
        })
