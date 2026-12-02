import hmac
import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)
PAGE_MAX = 200


def _json(data, status=200):
    return request.make_json_response(data, status=status)


def _int(val, default=0):
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


class OtmHouseApi(http.Controller):
    """Read-only public API consumed by the Next.js website (BFF)."""

    # ---- guards --------------------------------------------------------
    def _key_ok(self):
        key = request.env["ir.config_parameter"].sudo().get_param("otm_house_system.api_key")
        if not key:
            return True
        sent = request.httprequest.headers.get("X-OTM-Key", "")
        return hmac.compare_digest(sent, key)

    def _programme_access(self, programme):
        """None if allowed, else a (payload, status) tuple."""
        if not programme.exists() or programme.visibility == "hidden":
            return {"ok": False, "error": "Not found"}, 404
        if programme.visibility == "login" and request.env.user._is_public():
            return {"ok": False, "error": "Login required", "code": "login"}, 401
        return None

    @staticmethod
    def _house_vals(h, with_photo_url=True):
        return {
            "id": h.id, "name": h.name, "code": h.code or "", "color": h.color or "#1d4ed8",
            "motto": h.motto or "", "description": h.description or "",
            "logo": f"/otm/house/img/house/{h.id}" if h.logo else "",
            "student_count": h.student_count, "boys": h.boys_count, "girls": h.girls_count,
            "captain": ({"id": h.captain_id.id, "name": h.captain_id.name,
                         "class_name": h.captain_id.class_name or "",
                         "photo": f"/otm/house/img/student/{h.captain_id.id}"
                         if (h.captain_id.photo and h.programme_id.show_photos) else ""}
                        if h.captain_id else None),
        }

    @staticmethod
    def _programme_vals(p):
        return {
            "id": p.id, "name": p.name, "academic_year": p.academic_year or "",
            "description": p.description or "", "visibility": p.visibility,
            "show_photos": p.show_photos, "student_count": p.student_count,
            "state": p.state,
        }

    # ---- routes --------------------------------------------------------
    @http.route("/otm/house/api/programmes", type="http", auth="public", methods=["GET"], csrf=False)
    def programmes(self, **kw):
        if not self._key_ok():
            return _json({"ok": False, "error": "Forbidden"}, 403)
        progs = request.env["otm.house.programme"].sudo().search(
            [("visibility", "!=", "hidden"), ("state", "!=", "draft")], order="id desc")
        public = request.env.user._is_public()
        progs = progs.filtered(lambda p: p.visibility == "public" or not public)
        return _json({"ok": True, "programmes": [self._programme_vals(p) for p in progs]})

    @http.route("/otm/house/api/programme/<int:programme_id>", type="http", auth="public",
                methods=["GET"], csrf=False)
    def programme(self, programme_id, **kw):
        if not self._key_ok():
            return _json({"ok": False, "error": "Forbidden"}, 403)
        prog = request.env["otm.house.programme"].sudo().browse(programme_id)
        denied = self._programme_access(prog)
        if denied:
            return _json(*denied)
        return _json({"ok": True, "programme": self._programme_vals(prog),
                      "houses": [self._house_vals(h) for h in prog.house_ids.sorted("sequence")]})

    @http.route("/otm/house/api/house/<int:house_id>", type="http", auth="public",
                methods=["GET"], csrf=False)
    def house(self, house_id, q="", class_name="", gender="", page=1, limit=48, **kw):
        if not self._key_ok():
            return _json({"ok": False, "error": "Forbidden"}, 403)
        house = request.env["otm.house"].sudo().browse(house_id)
        if not house.exists():
            return _json({"ok": False, "error": "Not found"}, 404)
        prog = house.programme_id
        denied = self._programme_access(prog)
        if denied:
            return _json(*denied)
        limit = max(1, min(_int(limit, 48), PAGE_MAX))
        page = max(1, _int(page, 1))
        domain = [("house_id", "=", house.id)]
        if q:
            domain += ["|", ("name", "ilike", q), ("admission_no", "ilike", q)] \
                if prog.show_admission_no else [("name", "ilike", q)]
        if class_name:
            domain.append(("class_name", "=", class_name))
        if gender in ("male", "female", "other"):
            domain.append(("gender", "=", gender))
        Student = request.env["otm.house.student"].sudo()
        total = Student.search_count(domain)
        recs = Student.search(domain, order="class_name, division, name",
                              limit=limit, offset=(page - 1) * limit)
        classes = sorted({c for c in house.student_ids.mapped("class_name") if c})
        return _json({
            "ok": True, "programme": self._programme_vals(prog),
            "house": self._house_vals(house), "classes": classes,
            "total": total, "page": page, "limit": limit,
            "students": [{
                "id": s.id, "name": s.name, "class_name": s.class_name or "",
                "division": s.division or "", "gender": s.gender or "",
                "admission_no": (s.admission_no or "") if prog.show_admission_no else "",
                "is_captain": s.is_captain,
                "photo": f"/otm/house/img/student/{s.id}" if (s.photo and prog.show_photos) else "",
            } for s in recs],
        })

    @http.route("/otm/house/img/<string:kind>/<int:rec_id>", type="http", auth="public",
                methods=["GET"], csrf=False)
    def image(self, kind, rec_id, w=0, **kw):
        if kind == "house":
            rec = request.env["otm.house"].sudo().browse(rec_id)
            field = "logo"
            prog = rec.programme_id if rec.exists() else None
        elif kind == "student":
            rec = request.env["otm.house.student"].sudo().browse(rec_id)
            field = "photo"
            prog = rec.programme_id if rec.exists() else None
            if prog and not prog.show_photos:
                return request.not_found()
        else:
            return request.not_found()
        if not prog or self._programme_access(prog) or not rec[field]:
            return request.not_found()
        size = min(max(_int(w, 0), 0), 640)
        stream = request.env["ir.binary"]._get_image_stream_from(
            rec, field, width=size, height=size)
        return stream.get_response(max_age=3600)
