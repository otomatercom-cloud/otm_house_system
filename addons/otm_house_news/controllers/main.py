import hmac

import pytz

from odoo import http
from odoo.http import request

PAGE = 12


def _json(data, status=200):
    return request.make_json_response(data, status=status)


def _int(v, d=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return d


class OtmNewsApi(http.Controller):
    def _key_ok(self):
        key = request.env["ir.config_parameter"].sudo().get_param("otm_house_system.api_key")
        return True if not key else hmac.compare_digest(request.httprequest.headers.get("X-OTM-Key", ""), key)

    def _search(self, extra=None):
        News = request.env["otm.news"].sudo()
        recs = News.search(News._live_domain() + (extra or []))
        public = request.env.user._is_public()

        def ok(n):
            p = n.programme_id
            return not p or (p.visibility != "hidden" and not (p.visibility == "login" and public))
        return recs.filtered(ok)

    @staticmethod
    def _vals(n, full=False):
        local = pytz.utc.localize(n.publish_date).astimezone(pytz.timezone("Asia/Kolkata"))
        v = {"id": n.id, "title": n.name, "kind": n.kind, "level": n.level, "summary": n.summary or "",
             "link": n.link_url or "", "pinned": n.pinned, "banner": n.banner,
             "image": f"/otm/news/img/{n.id}" if n.image else "",
             "date": local.strftime("%d %b %Y"), "ts": int(n.publish_date.timestamp())}
        if full:
            v["body"] = n.body or ""
        return v

    @http.route("/otm/house/api/news", type="http", auth="public", methods=["GET"], csrf=False)
    def news(self, kind="", page=1, limit=PAGE, **kw):
        if not self._key_ok():
            return _json({"ok": False, "error": "Forbidden"}, 403)
        extra = [("kind", "=", kind)] if kind in ("news", "notice") else []
        recs = self._search(extra)
        limit = min(max(_int(limit, PAGE), 1), 50)
        page = max(_int(page, 1), 1)
        return _json({"ok": True, "total": len(recs), "page": page, "pages": max(-(-len(recs) // limit), 1),
                      "items": [self._vals(n) for n in recs[(page - 1) * limit: page * limit]]})

    @http.route("/otm/house/api/notifications", type="http", auth="public", methods=["GET"], csrf=False)
    def notifications(self, **kw):
        """Bell + banner feed: live notices (and pinned/banner news), newest first."""
        if not self._key_ok():
            return _json({"ok": False, "error": "Forbidden"}, 403)
        recs = self._search().filtered(lambda n: n.kind == "notice" or n.banner)
        recs = recs.sorted(lambda n: n.publish_date, reverse=True)[:10]
        return _json({"ok": True, "items": [self._vals(n) for n in recs],
                      "banner": next((self._vals(n) for n in recs if n.banner), None)})

    @http.route("/otm/house/api/news/<int:news_id>", type="http", auth="public", methods=["GET"], csrf=False)
    def one(self, news_id, **kw):
        if not self._key_ok():
            return _json({"ok": False, "error": "Forbidden"}, 403)
        n = self._search([("id", "=", news_id)])
        if not n:
            return _json({"ok": False, "error": "Not found"}, 404)
        return _json({"ok": True, "item": self._vals(n, full=True)})

    @http.route("/otm/news/img/<int:news_id>", type="http", auth="public", methods=["GET"], csrf=False)
    def image(self, news_id, w=0, **kw):
        if not self._key_ok():
            return request.not_found()
        n = self._search([("id", "=", news_id)])
        if not n or not n.image:
            return request.not_found()
        size = min(max(_int(w), 0), 1600)
        return request.env["ir.binary"]._get_image_stream_from(n, "image", width=size, height=size).get_response(max_age=3600)
