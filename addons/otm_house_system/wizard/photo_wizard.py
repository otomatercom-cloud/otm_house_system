import base64
import io
import re
import zipfile

from odoo import _, fields, models
from odoo.exceptions import UserError

MAX_FILES = 3000
MAX_BYTES = 6 * 1024 * 1024


def _is_image(b):
    return (b[:3] == b"\xff\xd8\xff" or b[:8] == b"\x89PNG\r\n\x1a\n"
            or (b[:4] == b"RIFF" and b[8:12] == b"WEBP"))


def _key(txt):
    return re.sub(r"[^a-z0-9]", "", str(txt or "").lower())


class OtmHousePhotoWizard(models.TransientModel):
    _name = "otm.house.photo.wizard"
    _description = "Bulk Photo Upload (ZIP)"

    programme_id = fields.Many2one("otm.house.programme", required=True, readonly=True)
    file = fields.Binary(string="ZIP of photos")
    filename = fields.Char()
    match_by = fields.Selection(
        [("admission_no", "File name = Admission No"), ("name", "File name = Student Name")],
        string="Match By", default="admission_no", required=True)
    result = fields.Text(readonly=True)
    state = fields.Selection([("draft", "Draft"), ("done", "Done")], default="draft")

    def action_upload(self):
        self.ensure_one()
        if not self.file:
            raise UserError(_("Please choose a ZIP file."))
        try:
            zf = zipfile.ZipFile(io.BytesIO(base64.b64decode(self.file)))
        except zipfile.BadZipFile as e:
            raise UserError(_("This is not a valid ZIP file.")) from e
        students = self.env["otm.house.student"].search(
            [("programme_id", "=", self.programme_id.id)])
        index = {}
        for s in students:
            k = _key(s.admission_no if self.match_by == "admission_no" else s.name)
            if k:
                index.setdefault(k, []).append(s)
        matched = 0
        unmatched = []
        infos = [i for i in zf.infolist() if not i.is_dir()
                 and "__MACOSX" not in i.filename and not i.filename.split("/")[-1].startswith(".")]
        if len(infos) > MAX_FILES:
            raise UserError(_("Too many files (max %s per ZIP).", MAX_FILES))
        for info in infos:
            base = info.filename.split("/")[-1]
            stem = base.rsplit(".", 1)[0]
            if info.file_size > MAX_BYTES:
                unmatched.append(base + " (too large)")
                continue
            data = zf.read(info)
            if not _is_image(data):
                unmatched.append(base + " (not an image)")
                continue
            targets = index.get(_key(stem))
            if not targets or len(targets) > 1:
                unmatched.append(base + (" (ambiguous)" if targets else ""))
                continue
            targets[0].photo = base64.b64encode(data)
            matched += 1
        msg = _("Photos matched: %(m)s | Not matched: %(u)s", m=matched, u=len(unmatched))
        if unmatched:
            msg += "\n\n" + "\n".join(unmatched[:60])
        self.write({"result": msg, "state": "done"})
        return {
            "type": "ir.actions.act_window", "res_model": self._name, "res_id": self.id,
            "view_mode": "form", "target": "new",
        }
