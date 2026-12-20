from odoo import api, fields, models, tools


class OtmElectionResult(models.Model):
    """Read-only SQL view: votes per candidate with winner/tie, for closed/published elections
    (and live for TEST copies). Same winner rule as otm.election.candidate._compute_results."""
    _name = "otm.election.result"
    _description = "Election Result"
    _auto = False
    _order = "election_id desc, post_id, house_id, votes desc, id"

    election_id = fields.Many2one("otm.election", readonly=True)
    post_id = fields.Many2one("otm.election.post", readonly=True)
    house_id = fields.Many2one("otm.house", string="House", readonly=True)
    candidate_id = fields.Many2one("otm.election.candidate", string="Candidate Record", readonly=True)
    student_id = fields.Many2one("otm.house.student", string="Candidate", readonly=True)
    number = fields.Integer(string="Ballot No.", readonly=True)
    votes = fields.Integer(readonly=True)
    position = fields.Integer(string="Rank", readonly=True)
    result = fields.Selection([("won", "Won"), ("tie", "Tie"), ("lost", "Not elected")], readonly=True)
    election_state = fields.Selection(related="election_id.state")
    is_test = fields.Boolean(string="Test copy", readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW otm_election_result AS (
              WITH cnt AS (
                SELECT c.id, c.election_id, c.post_id, c.house_id, c.student_id, c.number,
                       p.seats, p.scope, e.state AS estate, (e.source_election_id IS NOT NULL) AS is_test,
                       (SELECT COUNT(*) FROM otm_election_vote v WHERE v.candidate_id = c.id) AS votes
                  FROM otm_election_candidate c
                  JOIN otm_election_post p ON p.id = c.post_id
                  JOIN otm_election e ON e.id = c.election_id
                 WHERE c.state = 'approved'
                   AND (e.state IN ('closed', 'published') OR e.source_election_id IS NOT NULL)
              ), r AS (
                SELECT cnt.*,
                       (SELECT COUNT(*) FROM cnt o WHERE o.post_id = cnt.post_id
                           AND (cnt.scope <> 'house' OR o.house_id IS NOT DISTINCT FROM cnt.house_id)
                           AND o.votes > cnt.votes) AS better,
                       (SELECT COUNT(*) FROM cnt o WHERE o.post_id = cnt.post_id
                           AND (cnt.scope <> 'house' OR o.house_id IS NOT DISTINCT FROM cnt.house_id)
                           AND o.votes = cnt.votes) AS same
                  FROM cnt
              )
              SELECT id, id AS candidate_id, election_id, post_id,
                     CASE WHEN scope = 'house' THEN house_id END AS house_id,
                     student_id, number, votes, better + 1 AS position, is_test,
                     CASE WHEN votes > 0 AND better + same <= seats THEN 'won'
                          WHEN votes > 0 AND better < seats THEN 'tie'
                          ELSE 'lost' END AS result
                FROM r
            )""")
