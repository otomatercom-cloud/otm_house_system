import hmac

from odoo import http
from odoo.http import request

PAGE = 48


def _json(data, status=200):
    return request.make_json_response(data, status=status)


def _int(v, d=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return d


class OtmGalleryApi(http.Controller):
    def _key_ok(self):
        key = request.env["ir.config_parameter"].sudo().get_param("otm_house_system.api_key")
        return True if not key else hmac.compare_digest(request.httprequest.headers.get("X-OTM-Key", ""), key)

    def _visible(self, cat):
        if not cat.exists() or not cat.active or not cat.published:
            return False
        prog = cat.programme_id
        if prog and (prog.visibility == "hidden" or prog.state == "draft"):
            return False
        if prog and prog.visibility == "login" and request.env.user._is_public():
            return False
        return True

    @http.route("/otm/house/api/gallery", type="http", auth="public", methods=["GET"], csrf=False)
    def categories(self, **kw):
        if not self._key_ok():
            return _json({"ok": False, "error": "Forbidden"}, 403)
        cats = request.env["otm.gallery.category"].sudo().search([("published", "=", True)])
        cats = cats.filtered(self._visible)
        return _json({"ok": True, "categories": [{
            "id": c.id, "name": c.name, "emoji": c.emoji or "", "count": len(c.photo_ids.filtered(
                lambda p: p.state == "done" and not p.hidden)),
            "cover": f"/otm/gallery/img/{c.photo_ids.filtered(lambda p: p.state == 'done' and not p.hidden)[:1].id}"
            if c.photo_ids.filtered(lambda p: p.state == "done" and not p.hidden) else "",
            "programme": c.programme_id.name or "",
        } for c in cats]})

    @http.route("/otm/house/api/gallery/<int:cat_id>", type="http", auth="public", methods=["GET"], csrf=False)
    def photos(self, cat_id, page=1, **kw):
        if not self._key_ok():
            return _json({"ok": False, "error": "Forbidden"}, 403)
        cat = request.env["otm.gallery.category"].sudo().browse(cat_id)
        if not self._visible(cat):
            return _json({"ok": False, "error": "Not found"}, 404)
        photos = cat.photo_ids.filtered(lambda p: p.state == "done" and not p.hidden)
        page = max(_int(page, 1), 1)
        chunk = photos[(page - 1) * PAGE: page * PAGE]
        return _json({"ok": True, "category": {"id": cat.id, "name": cat.name, "emoji": cat.emoji or ""},
                      "total": len(photos), "page": page, "pages": max(-(-len(photos) // PAGE), 1),
                      "photos": [{"id": p.id, "name": p.name or ""} for p in chunk]})

    @http.route("/otm/gallery/img/<int:photo_id>", type="http", auth="public", methods=["GET"], csrf=False)
    def image(self, photo_id, w=0, **kw):
        if not self._key_ok():
            return request.not_found()
        photo = request.env["otm.gallery.photo"].sudo().browse(photo_id)
        if not photo.exists() or photo.state != "done" or photo.hidden or not self._visible(photo.category_id):
            return request.not_found()
        size = min(max(_int(w), 0), 1600)
        stream = request.env["ir.binary"]._get_image_stream_from(photo, "image", width=size, height=size)
        return stream.get_response(max_age=86400)
