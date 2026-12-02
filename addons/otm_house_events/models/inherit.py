from odoo import _, api, fields, models


class OtmHouseProgramme(models.Model):
    _inherit = "otm.house.programme"

    event_ids = fields.One2many("otm.house.event", "programme_id", string="Event List")
    event_count = fields.Integer(compute="_compute_event_counts", string="Events")
    completed_event_count = fields.Integer(compute="_compute_event_counts", string="Results declared")
    champion_house_id = fields.Many2one("otm.house", compute="_compute_champion", string="Leading House")

    @api.depends("event_ids", "event_ids.state")
    def _compute_event_counts(self):
        for rec in self:
            rec.event_count = len(rec.event_ids)
            rec.completed_event_count = len(rec.event_ids.filtered(lambda e: e.state == "completed"))

    def _compute_champion(self):
        for rec in self:
            board = rec._leaderboard()
            rec.champion_house_id = board[0]["house"] if board and board[0]["points"] > 0 else False

    def _leaderboard(self):
        """Ranked list of dicts: house, points, gold/silver/bronze, by_category, rank."""
        self.ensure_one()
        Entry = self.env["otm.house.event.entry"].sudo()
        dom = [("programme_id", "=", self.id), ("event_state", "=", "completed")]
        pts = {h.id: 0 for h in self.house_ids}
        cat = {h.id: [] for h in self.house_ids}
        for house, category, total in Entry._read_group(dom, ["house_id", "category_id"], ["points:sum"]):
            if house.id in pts:
                pts[house.id] += total
                cat[house.id].append({"category": category.name or _("Other"),
                                      "emoji": category.emoji or "", "points": total})
        medals = {h.id: {"1": 0, "2": 0, "3": 0} for h in self.house_ids}
        for house, pos, n in Entry._read_group(dom + [("position", "!=", False)],
                                               ["house_id", "position"], ["__count"]):
            if house.id in medals:
                medals[house.id][pos] = n
        rows = [{
            "house": h, "points": pts[h.id], "gold": medals[h.id]["1"],
            "silver": medals[h.id]["2"], "bronze": medals[h.id]["3"],
            "by_category": sorted(cat[h.id], key=lambda c: -c["points"]),
        } for h in self.house_ids]
        rows.sort(key=lambda r: (-r["points"], -r["gold"], -r["silver"], -r["bronze"], r["house"].sequence))
        prev, rank = None, 0
        for i, r in enumerate(rows, start=1):
            key = (r["points"], r["gold"], r["silver"], r["bronze"])
            if key != prev:
                rank = i
            r["rank"], prev = rank, key
        return rows

    def action_view_events(self):
        self.ensure_one()
        return {"type": "ir.actions.act_window", "name": _("Events"),
                "res_model": "otm.house.event", "view_mode": "list,calendar,form",
                "domain": [("programme_id", "=", self.id)],
                "context": {"default_programme_id": self.id}}

    def action_view_leaderboard(self):
        self.ensure_one()
        return {"type": "ir.actions.act_window", "name": _("House Points"),
                "res_model": "otm.house.event.entry", "view_mode": "pivot,graph,list",
                "domain": [("programme_id", "=", self.id), ("event_state", "=", "completed")]}


class OtmHouse(models.Model):
    _inherit = "otm.house"

    total_points = fields.Integer(compute="_compute_points_summary", string="Points")
    gold_count = fields.Integer(compute="_compute_points_summary", string="1st places")
    silver_count = fields.Integer(compute="_compute_points_summary", string="2nd places")
    bronze_count = fields.Integer(compute="_compute_points_summary", string="3rd places")
    rank = fields.Integer(compute="_compute_points_summary", string="Rank")

    def _compute_points_summary(self):
        self.total_points = self.gold_count = self.silver_count = self.bronze_count = self.rank = 0
        for prog in self.programme_id:
            board = {r["house"].id: r for r in prog._leaderboard()}
            for house in self.filtered(lambda h: h.programme_id == prog):
                r = board.get(house.id)
                if r:
                    house.total_points, house.gold_count = r["points"], r["gold"]
                    house.silver_count, house.bronze_count, house.rank = r["silver"], r["bronze"], r["rank"]
