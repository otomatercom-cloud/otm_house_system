import io
from unittest.mock import patch

from PIL import Image

from odoo.tests import HttpCase, tagged

from ..models import providers as P


def _png(color=(200, 30, 30)):
    buf = io.BytesIO()
    Image.new("RGB", (40, 20), color).save(buf, "PNG")
    return buf.getvalue()


@tagged("post_install", "-at_install", "otm_house_gallery")
class TestGallery(HttpCase):
    def test_folder_parsing(self):
        self.assertEqual(P.google_folder_id("https://drive.google.com/drive/folders/1AbC_dEf-123456789?usp=sharing"),
                         "1AbC_dEf-123456789")
        self.assertTrue(P.onedrive_share_token("https://1drv.ms/f/s!abc").startswith("u!"))
        with self.assertRaises(P.DriveError):
            P.google_folder_id("nonsense")

    def test_sync_and_serve(self):
        cat = self.env["otm.gallery.category"].create({
            "name": "Music", "provider": "google", "folder_url": "https://drive.google.com/drive/folders/FOLDERID123456789"})
        self.env["ir.config_parameter"].sudo().set_param("otm_house_gallery.google_api_key", "k")
        items = [{"id": "a1", "name": "a.png", "url": None}, {"id": "b2", "name": "b.png", "url": None}]
        with patch.object(P, "google_list", return_value=items), \
                patch.object(P, "google_download", side_effect=[_png(), P.DriveError("boom")]):
            cat.action_sync()
        states = {p.remote_id: p.state for p in cat.photo_ids}
        self.assertEqual(states, {"a1": "done", "b2": "failed"})
        self.assertEqual(cat.photo_count, 1)
        # removed from drive -> removed here; failed one retried
        with patch.object(P, "google_list", return_value=[items[1]]), \
                patch.object(P, "google_download", return_value=_png((1, 2, 3))):
            cat.action_sync()
        self.assertEqual(cat.photo_ids.mapped("remote_id"), ["b2"])
        self.assertEqual(cat.photo_ids.state, "done")
        photo = cat.photo_ids
        r = self.url_open(f"/otm/house/api/gallery").json()
        self.assertEqual(r["categories"][0]["count"], 1)
        r = self.url_open(f"/otm/house/api/gallery/{cat.id}").json()
        self.assertEqual(r["total"], 1)
        res = self.url_open(f"/otm/gallery/img/{photo.id}?w=64")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.headers["Content-Type"].startswith("image/"))
        cat.published = False
        self.assertEqual(self.url_open(f"/otm/gallery/img/{photo.id}").status_code, 404)

    def test_onedrive_list(self):
        class R:
            ok, status_code = True, 200
            def json(self):
                return {"value": [{"id": "1", "name": "x.jpg", "file": {}, "@content.downloadUrl": "http://d/1"},
                                  {"id": "2", "name": "doc.pdf", "file": {}}, {"id": "3", "name": "sub", "folder": {}}]}
        with patch.object(P.requests, "get", return_value=R()):
            out = P.onedrive_list("https://1drv.ms/f/s!abc")
        self.assertEqual([i["id"] for i in out], ["1"])
        self.assertEqual(out[0]["url"], "http://d/1")
