import base64
import logging

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.image import image_process

from . import providers as P

_logger = logging.getLogger(__name__)
BATCH = 30


class OtmGalleryCategory(models.Model):
    _name = "otm.gallery.category"
    _description = "Gallery Category (mapped to a drive folder)"
    _order = "sequence, id"

    name = fields.Char(required=True)
    emoji = fields.Char(string="Icon", default="📸")
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    published = fields.Boolean(string="Show on website", default=True)
    programme_id = fields.Many2one("otm.house.programme", string="Programme",
                                   help="Optional: show only under this programme.")
    provider = fields.Selection([("google", "Google Drive"), ("onedrive", "OneDrive")],
                                required=True, default="google")
    folder_url = fields.Char(string="Folder share link",
                             help="Folder must be shared as 'Anyone with the link'.")
    auto_sync = fields.Boolean(string="Auto sync", default=True)
    last_sync = fields.Datetime(readonly=True)
    sync_message = fields.Char(readonly=True)
    photo_ids = fields.One2many("otm.gallery.photo", "category_id")
    photo_count = fields.Integer(compute="_compute_counts", string="Photos")
    pending_count = fields.Integer(compute="_compute_counts", string="Pending")
    cover_id = fields.Many2one("otm.gallery.photo", compute="_compute_counts")

    @api.depends("photo_ids.state")
    def _compute_counts(self):
        for rec in self:
            done = rec.photo_ids.filtered(lambda p: p.state == "done")
            rec.photo_count = len(done)
            rec.pending_count = len(rec.photo_ids) - len(done)
            rec.cover_id = done[:1]

    # ---- provider plumbing --------------------------------------------
    def _param(self, key):
        return self.env["ir.config_parameter"].sudo().get_param(f"otm_house_gallery.{key}") or ""

    def _list_remote(self):
        self.ensure_one()
        if not self.folder_url:
            raise UserError(_("Set the folder share link first."))
        if self.provider == "google":
            return P.google_list(self.folder_url, self._param("google_api_key"))
        return P.onedrive_list(self.folder_url, self._param("onedrive_token") or None)

    def _download(self, item):
        if self.provider == "google":
            return P.google_download(item, self._param("google_api_key"))
        return P.onedrive_download(item)

    # ---- sync ------------------------------------------------------------
    def _sync_list(self):
        """Create/remove photo records to match the drive. Returns remote items by id."""
        self.ensure_one()
        items = self._list_remote()
        by_id = {i["id"]: i for i in items}
        existing = {p.remote_id: p for p in self.photo_ids}
        vals = [{"category_id": self.id, "remote_id": i["id"], "name": i["name"], "sequence": n}
                for n, i in enumerate(items) if i["id"] not in existing]
        if vals:
            self.env["otm.gallery.photo"].create(vals)
        gone = self.photo_ids.filtered(lambda p: p.remote_id not in by_id)
        gone.unlink()
        self.photo_ids.filtered(lambda p: p.state == "failed").write({"state": "pending", "error": False})
        self.write({"last_sync": fields.Datetime.now(), "sync_message": _("%s photos on drive", len(items))})
        return by_id

    def _download_pending(self, limit=BATCH, remote=None, commit=False):
        """Download up to `limit` pending photos. Returns how many were attempted."""
        self.ensure_one()
        pending = self.photo_ids.filtered(lambda p: p.state == "pending")[:limit]
        if not pending:
            return 0
        if remote is None:
            remote = {i["id"]: i for i in self._list_remote()}  # fresh (OneDrive links expire)
        for photo in pending:
            item = remote.get(photo.remote_id)
            try:
                if not item:
                    raise P.DriveError("Missing on drive")
                raw = self._download(item)
                photo.write({"image": base64.b64encode(image_process(raw, size=(1600, 1600), quality=82)),
                             "state": "done", "error": False})
            except Exception as e:  # keep going; one bad file must not stop the batch
                _logger.warning("Gallery photo %s failed: %s", photo.name, e)
                photo.write({"state": "failed", "error": str(e)[:200]})
            if commit:
                self.env.cr.commit()
        return len(pending)

    def action_sync(self):
        for rec in self:
            try:
                remote = rec._sync_list()
                rec._download_pending(BATCH, remote)
            except P.DriveError as e:
                raise UserError(str(e)) from e
        return {"type": "ir.actions.client", "tag": "display_notification",
                "params": {"title": _("Gallery sync"), "type": "success", "sticky": False,
                           "message": _("Synced. Remaining photos download automatically every 15 minutes.")}}

    @api.model
    def _cron_sync(self):
        budget = BATCH
        for cat in self.search([("auto_sync", "=", True), ("folder_url", "!=", False)]):
            try:
                day_old = not cat.last_sync or cat.last_sync < fields.Datetime.subtract(fields.Datetime.now(), days=1)
                remote = cat._sync_list() if day_old else None
                budget -= cat._download_pending(budget, remote, commit=True)
            except Exception as e:
                _logger.warning("Gallery cron %s failed: %s", cat.name, e)
                cat.sync_message = str(e)[:200]
            if budget <= 0:
                break

    def action_view_photos(self):
        self.ensure_one()
        return {"type": "ir.actions.act_window", "name": self.name, "res_model": "otm.gallery.photo",
                "view_mode": "kanban,list", "domain": [("category_id", "=", self.id)],
                "context": {"default_category_id": self.id}}
