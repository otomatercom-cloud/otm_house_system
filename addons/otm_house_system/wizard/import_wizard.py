import base64
import io
import re
import warnings

from odoo import _, fields, models
from odoo.exceptions import UserError

HEADER_MAP = {
    "name": "name", "studentname": "name", "student": "name", "fullname": "name",
    "admissionno": "admission_no", "admissionnumber": "admission_no",
    "admno": "admission_no", "admission": "admission_no", "regno": "admission_no",
    "rollno": "admission_no", "id": "admission_no",
    "class": "class_name", "classname": "class_name", "std": "class_name",
    "standard": "class_name", "grade": "class_name", "course": "class_name",
    "division": "division", "div": "division", "section": "division", "batch": "division",
    "gender": "gender", "sex": "gender",
}
GENDER_MAP = {
    "m": "male", "male": "male", "boy": "male", "b": "male",
    "f": "female", "female": "female", "girl": "female", "g": "female",
    "o": "other", "other": "other",
}


def _norm(txt):
    return re.sub(r"[^a-z]", "", str(txt or "").lower())


def _cell(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


class OtmHouseImportWizard(models.TransientModel):
    _name = "otm.house.import.wizard"
    _description = "Import Students from Excel"

    programme_id = fields.Many2one("otm.house.programme", required=True, readonly=True)
    file = fields.Binary(string="Excel File (.xlsx)")
    filename = fields.Char()
    update_existing = fields.Boolean(string="Update existing (same Admission No)", default=True)
    result = fields.Text(string="Result", readonly=True)
    state = fields.Selection([("draft", "Draft"), ("done", "Done")], default="draft")

    def action_download_template(self):
        import xlsxwriter
        buf = io.BytesIO()
        wb = xlsxwriter.Workbook(buf, {"in_memory": True})
        ws = wb.add_worksheet("Students")
        head = wb.add_format({"bold": True, "bg_color": "#1d4ed8", "font_color": "#ffffff"})
        for i, h in enumerate(["Name", "Admission No", "Course", "Division", "Gender"]):
            ws.write(0, i, h, head)
            ws.set_column(i, i, 22)
        ws.write_row(1, 0, ["Aarav K", "A1001", "ACCA", "A", "Male"])
        ws.write_row(2, 0, ["Meera S", "A1002", "CMA USA", "A", "Female"])
        wb.close()
        att = self.env["ir.attachment"].create({
            "name": "house_students_template.xlsx",
            "datas": base64.b64encode(buf.getvalue()),
            "mimetype": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        })
        return {"type": "ir.actions.act_url", "url": f"/web/content/{att.id}?download=true",
                "target": "self"}

    def _read_rows(self):
        try:
            import openpyxl
        except ImportError as e:  # pragma: no cover
            raise UserError(_("Python package 'openpyxl' is required: pip install openpyxl")) from e
        raw = base64.b64decode(self.file)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
            except Exception as e:
                raise UserError(_("Could not read the file. Upload a valid .xlsx file.")) from e
            ws = wb.worksheets[0]
            rows = [list(r) for r in ws.iter_rows(values_only=True)]
            wb.close()
        rows = [r for r in rows if any(c not in (None, "") for c in r)]
        if not rows:
            raise UserError(_("The file is empty."))
        cols = {}
        for idx, h in enumerate(rows[0]):
            key = HEADER_MAP.get(_norm(h))
            if key and key not in cols:
                cols[key] = idx
        if "name" not in cols:
            raise UserError(_("Column 'Name' not found. Download the template and use its headings."))
        return cols, rows[1:]

    def action_import(self):
        self.ensure_one()
        if not self.file:
            raise UserError(_("Please choose an Excel file."))
        self.programme_id._check_unlocked()
        cols, rows = self._read_rows()
        Student = self.env["otm.house.student"]
        existing = {s.admission_no: s for s in Student.search(
            [("programme_id", "=", self.programme_id.id), ("admission_no", "!=", False)])}
        created = updated = skipped = 0
        errors = []
        seen = set()
        to_create = []

        def get(row, key):
            i = cols.get(key)
            return _cell(row[i]) if i is not None and i < len(row) else ""

        for n, row in enumerate(rows, start=2):
            name = get(row, "name")
            if not name:
                skipped += 1
                errors.append(_("Row %s: name is empty - skipped", n))
                continue
            adm = get(row, "admission_no")
            gender_raw = get(row, "gender")
            gender = GENDER_MAP.get(gender_raw.lower()) if gender_raw else False
            if gender_raw and not gender:
                errors.append(_("Row %(n)s: unknown gender '%(g)s' (left blank)", n=n, g=gender_raw))
            vals = {
                "name": name, "class_name": get(row, "class_name") or False,
                "division": get(row, "division") or False, "gender": gender,
            }
            if adm:
                if adm in seen:
                    skipped += 1
                    errors.append(_("Row %(n)s: duplicate admission no %(a)s in file - skipped", n=n, a=adm))
                    continue
                seen.add(adm)
                if adm in existing:
                    if self.update_existing:
                        existing[adm].write(vals)
                        updated += 1
                    else:
                        skipped += 1
                    continue
            vals.update({"admission_no": adm or False, "programme_id": self.programme_id.id})
            to_create.append(vals)
        if to_create:
            Student.create(to_create)
            created = len(to_create)
        msg = _("Created: %(c)s | Updated: %(u)s | Skipped: %(s)s", c=created, u=updated, s=skipped)
        if errors:
            msg += "\n\n" + "\n".join(errors[:50])
            if len(errors) > 50:
                msg += "\n... %s more" % (len(errors) - 50)
        self.write({"result": msg, "state": "done"})
        return {
            "type": "ir.actions.act_window", "res_model": self._name, "res_id": self.id,
            "view_mode": "form", "target": "new",
        }
