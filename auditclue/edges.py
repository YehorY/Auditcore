"""One edge table for every source (docs/experiments/edge_model/PROTOCOL.md, step 1).

Every fact of the case becomes a row of `edges` (src -> dst, layer, role, time, amount, value, entry, document) between rows of
`nodes` (id, type, attrs). Entries are nodes: the Z axis of the cube. Each row of a source table carries its origin (table, row
number), so `coverage()` can show that no row was lost, and `attrs` holds every column of that row that has no field of its own, so
no column is lost either (`graph_views` rebuilds the tables the rules read from these two tables alone). Built in two halves: after
S1 the books and registers (`*_books`), after S6 the documents (`*_docs`); `nodes` and `edges` are views over both.
"""

from __future__ import annotations

import chdb.session as chs

from auditclue.sql import quote, rows, table_exists

NODE_COLUMNS = "id String, type LowCardinality(String), origin LowCardinality(String), rn UInt64, attrs Map(String, String)"
EDGE_COLUMNS = (
    "src String, dst String, layer LowCardinality(String), role String, t Nullable(Date), amount Nullable(Float64), "
    "value String, entry String, document String, origin LowCardinality(String), rn UInt64, attrs Map(String, String)"
)
ATTRS = "@ATTRS@"  # where a select puts the map of the source row's other columns (the source table is aliased x)
# Node types that come from a table of their own: an edge pointing to one that is missing is lost information.
OWNED_TYPES = ("person", "party", "entry", "account", "document", "role", "item")
# Tables that are not facts of the case: results of the pipeline, or an index of the files.
DERIVED = {
    "flags", "hypotheses", "hypothesis_entries", "candidates", "ranking", "request_plan", "actor_groups", "documents_index",
    "unavailable", "evidence", "findings", "accomplices", "people", "branches", "branch_entries", "interest_links", "records_index",
    "nodes", "edges", "nodes_books", "edges_books", "nodes_docs", "edges_docs",
}
# Source tables this module turns into nodes or edges (an empty one is still mapped).
MAPPED = {
    "entries", "ledger_lines", "entry_parties", "persons", "person_roles", "subjects", "staff", "suppliers", "customers", "chart_of_accounts",
    "authority_matrix", "access_rights", "item_master", "delegations", "disclosures", "opening_items", "tax_filings", "share_register",
    "management_targets", "rent_schedule", "documents", "doc_fields", "doc_roles", "doc_messages", "message_signals", "doc_links",
}
# Their references are made by the pipeline itself, so one that points nowhere is a fault of the build. The other tables cite by
# free text (a register naming an entry or a person), and a citation of something the case does not hold is a fact of the data.
BUILT = {"entries", "ledger_lines", "entry_parties", "persons", "person_roles", "subjects", "documents", "doc_fields"}
# A row of these carries no fact of its own (the reason is in the summary).
EMPTY_WHEN: dict[str, tuple[str, str]] = {}
# Columns carried by a field of their own (id, src, dst, t, amount, value, entry, document) or by other edges; every other column of
# the row goes into attrs. Derived columns that the edges can recompute are listed too (subjects: counts, totals, dates).
CARRIED = {
    "entries": {"entry_number", "preparer_id", "approver_id", "accounts"},
    "ledger_lines": {"entry_number", "account", "posting_date", "preparer_id", "approver_id"},
    "entry_parties": {"entry_number", "subject_key", "employee_no", "rep_no"},  # the party, employee and rep edges
    "persons": {"person_id"},
    "person_roles": {"person_id", "entry_number", "role"},
    "subjects": {"subject_key", "entry_count", "amount_total", "sources", "first_date", "last_date"},
    "documents": {"document_id"},
    "doc_fields": {"document_id", "entry_number"},
    "doc_roles": {"document_id", "entry_number", "person_id"},
    "doc_messages": {"document_id", "entry_number", "from_id", "to_id"},
    "message_signals": {"document_id", "entry_number"},
    "doc_links": {"document_id", "entry_number"},
    "delegations": {"from", "to", "scope"},  # valid_from stays as written too: t is its parsed date and is empty when it does not parse
    "opening_items": {"settled_by"},
}
PID = r"extract({x}, '\\(([^()]*)\\) *$')"  # "Alex B. Example (p-00123)" -> p-00123
KEY = r"lowerUTF8(trimBoth(replaceRegexpAll({x}, '[[:space:]]+', ' ')))"


def _pid(x: str) -> str:
    return PID.format(x=x)


def _key(x: str) -> str:
    return KEY.format(x=x)


def _date(x: str) -> str:
    return f"toDateOrNull(toString({x}))"


def _num(x: str) -> str:
    return f"toFloat64OrNull(toString({x}))"


def _numbered(table: str) -> str:
    return f"(SELECT *, rowNumberInAllBlocks() AS rn FROM {table})"


def _party_of_registry(x: str, name: str) -> str:
    """A party named by its register id: the subject that carries it, else a party of the register alone, else (an id no register
    holds, e.g. a disclosure naming a payee) the party's name."""
    return (f"multiIf(sr.subject_key != '', concat('party:', sr.subject_key), sr.registered = 1, concat('party:', {x}), "
            f"concat('name:', {_key(name)}))")


def _create(db: chs.Session, half: str) -> None:
    for kind, columns in (("nodes", NODE_COLUMNS), ("edges", EDGE_COLUMNS)):
        db.query(f"DROP TABLE IF EXISTS {kind}_{half}")
        db.query(f"CREATE TABLE {kind}_{half} ({columns}) ENGINE = MergeTree ORDER BY (origin, rn)")
    for kind in ("nodes", "edges"):
        parts = [f"SELECT * FROM {kind}_{h}" for h in ("books", "docs") if table_exists(db, f"{kind}_{h}")]
        db.query(f"DROP VIEW IF EXISTS {kind}")
        db.query(f"CREATE VIEW {kind} AS {' UNION ALL '.join(parts)}")


def _attrs(db, table: str) -> str:
    """map(column, value) of every column of the source row (alias x) not carried by a field of its own."""
    cols = [r["name"] for r in rows(db, f"SELECT name FROM system.columns WHERE database = currentDatabase() AND table = {quote(table)} ORDER BY position")]
    keep = [c for c in cols if c not in CARRIED.get(table, set())]
    if not keep:
        return "map()"
    return "map(" + ", ".join(f"{quote(c)}, toString(x.`{c}`)" for c in keep) + ")"


def _node(db, half, origin, select):
    select = select.replace(ATTRS, f", {_attrs(db, origin)} AS attrs")
    db.query(f"INSERT INTO nodes_{half} SELECT id, type, {quote(origin)}, rn, attrs FROM ({select})")


def _edge(db, half, origin, layer, select):
    select = select.replace(ATTRS, f", {_attrs(db, origin)} AS attrs")
    db.query(
        f"INSERT INTO edges_{half} SELECT src, dst, {quote(layer)}, role, t, amount, value, entry, document, {quote(origin)}, rn, attrs FROM ({select})"
    )


def build_books(db: chs.Session) -> None:
    """The ledger and the registers: after S1."""
    _create(db, "books")
    has = lambda t: table_exists(db, t)  # noqa: E731
    ids = ["SELECT registry_id AS id, subject_key FROM subjects WHERE registry_id != ''"]
    ids += [f"SELECT {k} AS id, '' AS subject_key FROM {t}" for t, k in (("suppliers", "supplier_id"), ("customers", "customer_id")) if has(t)]
    reg = ("LEFT ANY JOIN (SELECT id AS registry_id, max(subject_key) AS subject_key, toUInt8(1) AS registered FROM ("
           + " UNION ALL ".join(ids) + ") GROUP BY id) AS sr ON sr.registry_id = {x}")
    _node(db, "books", "entries", f"SELECT concat('entry:', x.entry_number) AS id, 'entry' AS type, x.rn AS rn {ATTRS} FROM {_numbered('entries')} AS x")
    # what an entry is (pattern, kind of party, invoice, payroll month): one row per entry, so attributes of the entry node
    _node(db, "books", "entry_parties", f"SELECT concat('entry:', x.entry_number) AS id, 'entry' AS type, x.rn AS rn {ATTRS} "
          f"FROM {_numbered('entry_parties')} AS x")
    _node(db, "books", "persons", f"SELECT concat('person:', x.person_id) AS id, 'person' AS type, x.rn AS rn {ATTRS} FROM {_numbered('persons')} AS x")
    _node(db, "books", "subjects", f"SELECT concat('party:', x.subject_key) AS id, 'party' AS type, x.rn AS rn {ATTRS} FROM {_numbered('subjects')} AS x")
    # accounts: one node per account the ledger uses; the chart adds its name
    db.query("INSERT INTO nodes_books SELECT concat('account:', account), 'account', 'ledger_accounts', rowNumberInAllBlocks(), map() "
             "FROM (SELECT DISTINCT toString(account) AS account FROM ledger_lines)")
    if has("chart_of_accounts"):
        _node(db, "books", "chart_of_accounts", f"SELECT concat('account:', x.account) AS id, 'account' AS type, x.rn AS rn {ATTRS} "
              f"FROM {_numbered('chart_of_accounts')} AS x")
    for table, key in (("suppliers", "supplier_id"), ("customers", "customer_id")):
        if has(table):
            _node(db, "books", table, f"SELECT {_party_of_registry('x.' + key, 'x.name')} AS id, 'party' AS type, x.rn AS rn {ATTRS} "
                  f"FROM {_numbered(table)} AS x {reg.format(x='x.' + key)}")
    if has("authority_matrix"):
        _node(db, "books", "authority_matrix", f"SELECT concat('role:', x.role) AS id, 'role' AS type, x.rn AS rn {ATTRS} FROM {_numbered('authority_matrix')} AS x")
    if has("item_master"):
        _node(db, "books", "item_master", f"SELECT concat('item:', x.item) AS id, 'item' AS type, x.rn AS rn {ATTRS} FROM {_numbered('item_master')} AS x")

    # money: every ledger line, debit into the account, credit out of it
    _edge(db, "books", "ledger_lines", "money",
          "SELECT if(toFloat64(x.credit) > toFloat64(x.debit), concat('account:', toString(x.account)), concat('entry:', x.entry_number)) AS src, "
          "if(toFloat64(x.credit) > toFloat64(x.debit), concat('entry:', x.entry_number), concat('account:', toString(x.account))) AS dst, "
          "multiIf(toFloat64(x.credit) > toFloat64(x.debit), 'credit', toFloat64(x.debit) > 0, 'debit', 'zero') AS role, x.posting_date AS t, "
          "abs(toFloat64(x.debit) - toFloat64(x.credit)) AS amount, x.memo AS value, x.entry_number AS entry, '' AS document, x.rn AS rn "
          f"{ATTRS} FROM {_numbered('ledger_lines')} AS x")
    # money: whom an entry is about (party, employee paid, sales rep)
    person_of_no = "if(pn.person_id != '', concat('person:', pn.person_id), concat('employee_no:', {x}))"
    _edge(db, "books", "entry_parties", "money",
          "SELECT concat('entry:', ep.entry_number) AS src, dst, role, e.posting_date AS t, toFloat64(e.amount) AS amount, "
          "ep.invoice AS value, ep.entry_number AS entry, '' AS document, ep.rn AS rn, map() AS attrs FROM ("
          f"  SELECT x.*, arrayJoin(arrayFilter(p -> p.1 != '', ["
          f"    (if(x.subject_key != '', concat('party:', x.subject_key), ''), toString(x.pattern_id)), "
          f"    (if(x.employee_no != '', {person_of_no.format(x='x.employee_no')}, ''), 'employee'), "
          f"    (if(x.rep_no != '', {person_of_no.format(x='x.rep_no').replace('pn.', 'pr.')}, ''), 'sales_rep')])) AS pair, "
          "    pair.1 AS dst, pair.2 AS role "
          f"  FROM {_numbered('entry_parties')} AS x "
          "  LEFT ANY JOIN persons AS pn ON pn.employee_no = x.employee_no AND x.employee_no != '' "
          "  LEFT ANY JOIN persons AS pr ON pr.employee_no = x.rep_no AND x.rep_no != '') AS ep "
          "INNER JOIN entries AS e ON e.entry_number = ep.entry_number")
    # authority: who prepared and approved
    _edge(db, "books", "person_roles", "authority",
          "SELECT concat('person:', r.person_id) AS src, concat('entry:', r.entry_number) AS dst, toString(r.role) AS role, e.posting_date AS t, "
          f"CAST(NULL, 'Nullable(Float64)') AS amount, '' AS value, r.entry_number AS entry, '' AS document, r.rn AS rn, map() AS attrs FROM {_numbered('person_roles')} AS r "
          "INNER JOIN entries AS e ON e.entry_number = r.entry_number")
    _edge(db, "books", "persons", "authority",
          "SELECT concat('person:', person_id) AS src, concat('role:', authority_role) AS dst, 'holds_role' AS role, CAST(NULL, 'Nullable(Date)') AS t, "
          f"{_num('approval_limit')} AS amount, approval_limit AS value, '' AS entry, '' AS document, rn, map() AS attrs FROM {_numbered('persons')} "
          "WHERE authority_role != ''")
    if has("staff"):
        _edge(db, "books", "staff", "authority",
              "SELECT concat('person:', x.person_id) AS src, if(x.manager NOT IN ('', '-'), concat('person:', x.manager), 'none:manager') AS dst, 'reports_to' AS role, "
              f"CAST(NULL, 'Nullable(Date)') AS t, CAST(NULL, 'Nullable(Float64)') AS amount, '' AS value, '' AS entry, '' AS document, x.rn AS rn {ATTRS} "
              f"FROM {_numbered('staff')} AS x")
    if has("delegations"):
        _edge(db, "books", "delegations", "authority",
              f"SELECT concat('person:', {_pid('x.`from`')}) AS src, concat('person:', {_pid('x.`to`')}) AS dst, 'delegated' AS role, {_date('x.valid_from')} AS t, "
              "CAST(NULL, 'Nullable(Float64)') AS amount, x.scope AS value, '' AS entry, '' AS document, x.rn AS rn "
              f"{ATTRS} FROM {_numbered('delegations')} AS x")
    if has("access_rights"):
        _edge(db, "books", "access_rights", "authority",
              "SELECT concat('role:', x.role) AS src, concat('right:', x.`right`) AS dst, 'has_right' AS role, CAST(NULL, 'Nullable(Date)') AS t, "
              f"CAST(NULL, 'Nullable(Float64)') AS amount, x.title AS value, '' AS entry, '' AS document, x.rn AS rn {ATTRS} FROM {_numbered('access_rights')} AS x")
    # registry facts
    if has("disclosures"):
        _edge(db, "books", "disclosures", "registry",
              f"SELECT concat('person:', {_pid('x.employee')}) AS src, if(x.supplier_id IN ('', '-'), concat('name:', {_key('x.supplier')}), "
              f"{_party_of_registry('x.supplier_id', 'x.supplier')}) AS dst, 'declared_interest' AS role, {_date('x.filed_on')} AS t, "
              "CAST(NULL, 'Nullable(Float64)') AS amount, x.nature AS value, '' AS entry, '' AS document, x.rn AS rn "
              f"{ATTRS} FROM {_numbered('disclosures')} AS x {reg.format(x='x.supplier_id')}")
    if has("opening_items"):
        _edge(db, "books", "opening_items", "registry",
              f"SELECT {_party_of_registry(_pid('x.party'), "replaceRegexpOne(x.party, ' *[(][^()]*[)] *$', '')")} AS src, if(x.settled_by != '', concat('entry:', x.settled_by), concat('document_ref:', x.document)) AS dst, "
              f"concat('opening_', x.type) AS role, {_date('x.document_date')} AS t, {_num('x.amount')} AS amount, x.document AS value, "
              f"x.settled_by AS entry, '' AS document, x.rn AS rn {ATTRS} FROM {_numbered('opening_items')} AS x {reg.format(x=_pid('x.party'))}")
    if has("tax_filings"):
        _edge(db, "books", "tax_filings", "registry",
              f"SELECT concat('entry:', x.journal_entry) AS src, concat('agency:', {_key('x.tax_authority')}) AS dst, 'tax_filing' AS role, "
              f"{_date('x.filed_on')} AS t, {_num('x.amount')} AS amount, concat(x.tax, ' ', x.period) AS value, x.journal_entry AS entry, '' AS document, x.rn AS rn "
              f"{ATTRS} FROM {_numbered('tax_filings')} AS x")
    if has("management_targets"):
        _edge(db, "books", "management_targets", "registry",
              f"SELECT if(x.person_id != '', concat('person:', x.person_id), concat('name:', {_key('x.employee')})) AS src, "
              f"concat('metric:', {_key('x.metric')}) AS dst, 'target' AS role, CAST(NULL, 'Nullable(Date)') AS t, {_num('x.target')} AS amount, "
              "concat(x.period, ': target ', x.target, ', reported ', x.reported) AS value, '' AS entry, '' AS document, x.rn AS rn "
              f"{ATTRS} FROM {_numbered('management_targets')} AS x")
    if has("rent_schedule"):
        _edge(db, "books", "rent_schedule", "registry",
              f"SELECT 'company:self' AS src, if(s.subject_key != '', concat('party:', s.subject_key), concat('name:', {_key('x.landlord')})) AS dst, "
              f"'rent_due' AS role, CAST(NULL, 'Nullable(Date)') AS t, {_num('x.monthly_rent')} AS amount, concat(x.premises, ' ', x.lease) AS value, "
              f"'' AS entry, '' AS document, x.rn AS rn {ATTRS} FROM {_numbered('rent_schedule')} AS x "
              f"LEFT ANY JOIN subjects AS s ON s.subject_key = {_key('x.landlord')}")
    if has("share_register"):
        _edge(db, "books", "share_register", "registry",
              f"SELECT concat('name:', {_key('x.holder')}) AS src, 'company:self' AS dst, 'holds_shares' AS role, {_date('x.acquired_on')} AS t, "
              f"{_num('x.paid_in')} AS amount, concat(x.class, ' x', x.shares) AS value, '' AS entry, '' AS document, x.rn AS rn {ATTRS} "
              f"FROM {_numbered('share_register')} AS x")
    _implied(db, "books")


def build_docs(db: chs.Session) -> None:
    """What the documents say: after S6."""
    _create(db, "docs")
    has = lambda t: table_exists(db, t)  # noqa: E731
    if has("documents"):
        _node(db, "docs", "documents", f"SELECT concat('document:', x.document_id) AS id, 'document' AS type, x.rn AS rn {ATTRS} FROM {_numbered('documents')} AS x")
        _edge(db, "docs", "documents", "document",
              "SELECT concat('document:', document_id) AS src, concat('entry:', en) AS dst, 'supports' AS role, CAST(NULL, 'Nullable(Date)') AS t, "
              "CAST(NULL, 'Nullable(Float64)') AS amount, toString(kind) AS value, en AS entry, document_id AS document, rn, map() AS attrs "
              f"FROM {_numbered('documents')} ARRAY JOIN arrayDistinct(arrayConcat([entry_number], request_entries)) AS en WHERE en != ''")
    if has("doc_fields"):
        _edge(db, "docs", "doc_fields", "document",
              "SELECT concat('document:', x.document_id) AS src, concat('entry:', x.entry_number) AS dst, concat('states:', x.section, ':', x.field) AS role, "
              "CAST(NULL, 'Nullable(Date)') AS t, CAST(NULL, 'Nullable(Float64)') AS amount, x.value AS value, x.entry_number AS entry, x.document_id AS document, x.rn AS rn "
              f"{ATTRS} FROM {_numbered('doc_fields')} AS x")
    if has("doc_roles"):
        _edge(db, "docs", "doc_roles", "document",
              f"SELECT if(x.person_id != '', concat('person:', x.person_id), concat('name:', {_key('x.person_name')})) AS src, concat('document:', x.document_id) AS dst, "
              "concat('named_as:', x.role) AS role, CAST(NULL, 'Nullable(Date)') AS t, CAST(NULL, 'Nullable(Float64)') AS amount, x.person_name AS value, "
              f"x.entry_number AS entry, x.document_id AS document, x.rn AS rn {ATTRS} FROM {_numbered('doc_roles')} AS x")
    if has("doc_messages"):
        _edge(db, "docs", "doc_messages", "message",
              f"SELECT if(x.from_id != '', concat('person:', x.from_id), concat('name:', {_key('x.from_name')})) AS src, "
              f"if(x.to_id != '', concat('person:', x.to_id), concat('name:', {_key('x.to_name')})) AS dst, 'wrote' AS role, "
              "toDate(parseDateTimeBestEffortOrNull(x.sent_at)) AS t, CAST(NULL, 'Nullable(Float64)') AS amount, x.subject AS value, "
              f"x.entry_number AS entry, x.document_id AS document, x.rn AS rn {ATTRS} FROM {_numbered('doc_messages')} AS x")
    if has("message_signals"):
        _edge(db, "docs", "message_signals", "message",
              f"SELECT if(p != '', concat('person:', {_pid('p')}), concat('document:', x.document_id)) AS src, concat('entry:', x.entry_number) AS dst, "
              "concat('signal:', toString(x.label)) AS role, CAST(NULL, 'Nullable(Date)') AS t, CAST(NULL, 'Nullable(Float64)') AS amount, x.quote AS value, "
              f"x.entry_number AS entry, x.document_id AS document, x.rn AS rn {ATTRS} FROM {_numbered('message_signals')} AS x "
              "ARRAY JOIN if(empty(x.persons), [''], x.persons) AS p")
    if has("doc_links"):
        # whose identifier: a payee is a party by its name; staff and household are people by their name
        _edge(db, "docs", "doc_links", "identity",
              "SELECT multiIf(x.party = 'payee' AND s.subject_key != '', concat('party:', s.subject_key), "
              "  x.party != 'payee' AND pp.person_id != '', concat('person:', pp.person_id), concat('name:', x.name_key)) AS src, "
              "concat('ident:', toString(x.link_type), ':', x.value_key) AS dst, concat(toString(x.party), ':', toString(x.link_type)) AS role, "
              "CAST(NULL, 'Nullable(Date)') AS t, CAST(NULL, 'Nullable(Float64)') AS amount, x.value AS value, x.entry_number AS entry, "
              f"x.document_id AS document, x.rn AS rn {ATTRS} FROM {_numbered('doc_links')} AS x "
              "LEFT ANY JOIN subjects AS s ON s.subject_key = x.name_key "
              # a person is named by name or, on payslips, by person id
              f"LEFT ANY JOIN (SELECT person_id, {_key('name')} AS k FROM persons UNION ALL SELECT person_id, lowerUTF8(person_id) FROM persons) AS pp "
              "ON pp.k = x.name_key")
    _implied(db, "docs")


def _implied(db: chs.Session, half: str) -> None:
    """Nodes with no table of their own (an identifier, a name not matched to anyone, a right, an agency) exist because an edge names them."""
    owned = ", ".join(quote(t) for t in OWNED_TYPES)
    db.query(
        f"INSERT INTO nodes_{half} SELECT id, splitByChar(':', id)[1] AS type, 'implied', rowNumberInAllBlocks(), map() FROM ("
        f"  SELECT DISTINCT arrayJoin([src, dst]) AS id FROM edges_{half}) "
        f"WHERE splitByChar(':', id)[1] NOT IN ({owned}) AND id NOT IN (SELECT id FROM nodes)"
    )


def coverage(db: chs.Session) -> dict:
    """Per source table: its rows, the rows found in nodes or edges, the rows that carry no fact by design. Plus edges that point to an
    owned node that does not exist (`dangling` when the build made the reference, `cites_missing` when a source cited it), and tables
    of the case that nothing maps."""
    out: dict = {"tables": {}, "unmapped_tables": [], "dangling": {}, "cites_missing": {}}
    # rows are numbered once per query, so a table read by a node query and an edge query is counted on each side apart
    seen = {r["origin"]: r["n"] for r in rows(
        db, "SELECT origin, max(n) AS n FROM (SELECT origin, uniqExact(rn) AS n FROM nodes GROUP BY origin "
            "UNION ALL SELECT origin, uniqExact(rn) AS n FROM edges GROUP BY origin) GROUP BY origin")}
    tables = [r["name"] for r in rows(db, "SELECT name FROM system.tables WHERE database = currentDatabase() AND engine NOT LIKE '%View%'")]
    for t in sorted(tables):
        if t in DERIVED:
            continue
        if t not in MAPPED:
            out["unmapped_tables"].append(t)
            continue
        n = rows(db, f"SELECT count() AS n FROM {t}")[0]["n"]
        empty = rows(db, f"SELECT count() AS n FROM {t} WHERE {EMPTY_WHEN[t][0]}")[0]["n"] if t in EMPTY_WHEN else 0
        out["tables"][t] = {"rows": n, "in_graph": seen.get(t, 0), "no_fact": empty, "lost": n - seen.get(t, 0) - empty}
    owned = ", ".join(quote(t) for t in OWNED_TYPES)
    for r in rows(db, f"SELECT splitByChar(':', id)[1] AS type, origin, count() AS n, any(id) AS example FROM ("
                      f"  SELECT arrayJoin([src, dst]) AS id, origin FROM edges) WHERE type IN ({owned}) AND id NOT IN (SELECT id FROM nodes) "
                      "GROUP BY type, origin ORDER BY n DESC"):
        out["dangling" if r["origin"] in BUILT else "cites_missing"][f"{r['origin']} -> {r['type']}"] = {"n": r["n"], "example": r["example"]}
    out["nodes"] = rows(db, "SELECT type, uniqExact(id) AS n FROM nodes GROUP BY type ORDER BY n DESC")
    out["edges"] = rows(db, "SELECT layer, count() AS n FROM edges GROUP BY layer ORDER BY n DESC")
    out["lost_rows"] = sum(v["lost"] for v in out["tables"].values())
    # names no register resolves to a person or a party: identity the format cannot yet join
    out["unresolved_names"] = {r["origin"]: r["n"] for r in rows(
        db, "SELECT origin, count() AS n FROM edges WHERE startsWith(src, 'name:') OR startsWith(dst, 'name:') GROUP BY origin ORDER BY n DESC")}
    return out
