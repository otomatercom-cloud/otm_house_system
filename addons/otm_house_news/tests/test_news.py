from datetime import timedelta

from odoo import fields
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "otm_house_news")
class TestNews(HttpCase):
    def test_visibility_and_api(self):
        N = self.env["otm.news"]
        now = fields.Datetime.now()
        a = N.create({"name": "Sports Day", "kind": "news", "body": "<p>Hello</p><script>x()</script>"})
        b = N.create({"name": "Match at 3pm", "kind": "notice", "level": "urgent", "banner": True})
        N.create({"name": "Draft", "published": False})
        N.create({"name": "Old", "expiry_date": now - timedelta(hours=1)})
        N.create({"name": "Future", "publish_date": now + timedelta(days=1)})
        self.assertTrue(a.is_live and b.is_live)
        r = self.url_open("/otm/house/api/news").json()
        self.assertEqual({i["title"] for i in r["items"]}, {"Sports Day", "Match at 3pm"})
        r = self.url_open("/otm/house/api/news?kind=notice").json()
        self.assertEqual(r["total"], 1)
        r = self.url_open("/otm/house/api/notifications").json()
        self.assertEqual(r["banner"]["title"], "Match at 3pm")
        r = self.url_open(f"/otm/house/api/news/{a.id}").json()
        self.assertNotIn("<script", r["item"]["body"])
        self.assertEqual(self.url_open("/otm/house/api/news/999999").status_code, 404)
