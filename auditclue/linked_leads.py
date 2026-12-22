"""A link in the graph opens a lead (docs/experiments/linked_leads/PROTOCOL.md).

The rules of S2 look at entries; some schemes leave nothing odd there (rent at the agreed price to the approver's spouse). The papers
bought for other leads may still show that a person is tied to somebody the company pays. Every link path of `patterns.INTEREST`
that ends at a paid party or employee without a lead becomes an ordinary lead: flags of the rule `linked_payee`, grouped by S3, ranked
by S4, judged by S7. Links and entries are read from `nodes` and `edges` only.

The flags carry the source `document`, the same as the link evidence, so the link counts once: READY needs a second source.
"""

from chdb import session as chs

from auditclue.patterns import KEY, interest_links_sql
from auditclue.s3_hypotheses import build_hypotheses
from auditclue.sql import quote, rows, table_exists

RULE, SCHEME, LEVEL, SOURCE = "linked_payee", "hidden_interest", 2, "document"

# whom an entry pays: the party it names, or the employee it pays; `key` is what a link calls them, `lead` the lead's subject
PAID = (
    "SELECT e.entry AS entry, if(startsWith(e.dst, 'party:'), 'counterparty', 'person') AS subject_type, "
    "replaceRegexpOne(e.dst, '^(party|person):', '') AS subject_id, "
    "if(startsWith(e.dst, 'party:'), replaceOne(e.dst, 'party:', ''), n.k) AS key "
    "FROM edges AS e LEFT ANY JOIN (SELECT id, any(" + KEY("attrs['name']") + ") AS k FROM nodes WHERE origin = 'persons' GROUP BY id) AS n "
    "ON n.id = e.dst WHERE e.origin = 'entry_parties' AND e.role != 'sales_rep' "
    "AND (startsWith(e.dst, 'party:') OR startsWith(e.dst, 'person:'))"
)


def linked_subjects(db: chs.Session) -> list[dict]:
    """Paid subjects without a lead that a link path reaches: {subject_type, subject_id, detail}."""
    return rows(
        db,
        f"SELECT p.subject_type AS subject_type, p.subject_id AS subject_id, "
        "concat('linked to ', arrayStringConcat(arraySort(groupUniqArray(concat(l.person, ' (', l.link_type, ')'))), ', ')) AS detail "
        f"FROM (SELECT DISTINCT subject_type, subject_id, key FROM ({PAID})) AS p "
        f"INNER JOIN (SELECT DISTINCT person, subject_key, link_type FROM ({interest_links_sql()})) AS l ON l.subject_key = p.key "
        "WHERE concat(p.subject_type, ':', p.subject_id) NOT IN (SELECT hypothesis_id FROM hypotheses) "
        "GROUP BY subject_type, subject_id ORDER BY subject_type, subject_id",
    )


def open_leads(db: chs.Session) -> list[dict]:
    """Add the leads and regroup (S3). A lead once opened stays; later rounds only add."""
    if not (table_exists(db, "flags") and table_exists(db, "hypotheses")):
        return []
    found = linked_subjects(db)
    for s in found:
        t, sid = quote(s["subject_type"]), quote(s["subject_id"])
        db.query(
            f"INSERT INTO flags SELECT concat({quote(RULE + ':' + s['subject_id'] + ':')}, entry), {quote(RULE)}, {quote(SCHEME)}, {LEVEL}, "
            f"{quote(SOURCE)}, {t}, {sid}, entry, {quote(s['detail'])} FROM (SELECT DISTINCT entry FROM ({PAID}) WHERE subject_type = {t} AND subject_id = {sid})"
        )
    if found:
        build_hypotheses(db)
    return found
