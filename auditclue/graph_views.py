"""Unfold: the tables the S2 rules read, rebuilt from `nodes` and `edges` alone (docs/experiments/edge_model/PROTOCOL.md, step 1b).

`project(db)` writes them into the database `graph`. Running the unchanged rules there (`USE graph`) and comparing their flags with
the ones from the source tables shows whether the edge table carries every column and every meaning the rules use. Where a column has
an edge of its own (who prepared an entry, which accounts it moves, whom it is about) it is read from that edge, not from `attrs`.
"""

from __future__ import annotations

import chdb.session as chs

from auditclue.sql import rows, table_exists

DB = "graph"
TABLES = ("entries", "ledger_lines", "entry_parties", "persons", "subjects", "delegations", "opening_items")


def _a(col: str, alias: str = "n") -> str:
    return f"{alias}.attrs['{col}']"


def _money(x: str) -> str:
    return f"toDecimal64(toString(assumeNotNull({x})), 2)"  # a Float64 amount back to cents without binary rounding, never Nullable


def project(db: chs.Session) -> list[str]:
    db.query(f"DROP DATABASE IF EXISTS {DB}")
    db.query(f"CREATE DATABASE {DB}")
    who = ("SELECT entry, anyIf(replaceOne(src, 'person:', ''), role = 'preparer') AS p, anyIf(replaceOne(src, 'person:', ''), role = 'approver') AS a "
           "FROM default.edges WHERE origin = 'person_roles' GROUP BY entry")
    acc = ("SELECT entry, groupUniqArray(replaceOne(if(role = 'credit', src, dst), 'account:', '')) AS accounts "
           "FROM default.edges WHERE origin = 'ledger_lines' GROUP BY entry")
    db.query(
        f"CREATE TABLE {DB}.entries ENGINE = MergeTree ORDER BY entry_number AS "
        f"SELECT replaceOne(n.id, 'entry:', '') AS entry_number, toDate({_a('posting_date')}) AS posting_date, {_a('source')} AS source, "
        f"{_a('document_number')} AS document_number, {_a('memo')} AS memo, toDecimal64({_a('amount')}, 2) AS amount, "
        "w.p AS preparer_id, w.a AS approver_id, ac.accounts AS accounts "
        f"FROM default.nodes AS n LEFT JOIN ({who}) AS w ON w.entry = replaceOne(n.id, 'entry:', '') "
        f"LEFT JOIN ({acc}) AS ac ON ac.entry = replaceOne(n.id, 'entry:', '') WHERE n.origin = 'entries'"
    )
    db.query(
        f"CREATE TABLE {DB}.ledger_lines ENGINE = MergeTree ORDER BY (entry_number, line) AS "
        f"SELECT g.entry AS entry_number, toUInt32({_a('line', 'g')}) AS line, {_a('line_id', 'g')} AS line_id, {_a('parent_line_id', 'g')} AS parent_line_id, "
        f"assumeNotNull(g.t) AS posting_date, {_a('source', 'g')} AS source, {_a('document_number', 'g')} AS document_number, g.value AS memo, "
        "replaceOne(if(g.role = 'credit', g.src, g.dst), 'account:', '') AS account, "
        f"if(g.role = 'debit', {_money('g.amount')}, toDecimal64(0, 2)) AS debit, if(g.role = 'credit', {_money('g.amount')}, toDecimal64(0, 2)) AS credit, "
        f"{_a('preparer', 'g')} AS preparer, {_a('approver', 'g')} AS approver, {_a('status', 'g')} AS status, {_a('company', 'g')} AS company, "
        f"{_a('company_code', 'g')} AS company_code, w.p AS preparer_id, w.a AS approver_id "
        f"FROM default.edges AS g LEFT JOIN ({who}) AS w ON w.entry = g.entry WHERE g.origin = 'ledger_lines'"
    )
    # whom an entry is about: the party edge, the employee edge (a person's employee number, or an unmatched number), the rep edge
    number = ("if(startsWith(g.dst, 'employee_no:'), replaceOne(g.dst, 'employee_no:', ''), pn.attrs['employee_no'])")
    db.query(
        f"CREATE TABLE {DB}.entry_parties ENGINE = MergeTree ORDER BY entry_number AS "
        "WITH links AS (SELECT g.entry AS entry, "
        "  anyIf(replaceOne(g.dst, 'party:', ''), startsWith(g.dst, 'party:')) AS k, "
        f"  anyIf({number}, g.role = 'employee') AS n, anyIf({number}, g.role = 'sales_rep') AS rep "
        "  FROM default.edges AS g LEFT ANY JOIN (SELECT id, attrs FROM default.nodes WHERE origin = 'persons') AS pn ON pn.id = g.dst "
        "  WHERE g.origin = 'entry_parties' GROUP BY g.entry) "
        f"SELECT replaceOne(n.id, 'entry:', '') AS entry_number, {_a('source')} AS source, {_a('pattern_id')} AS pattern_id, "
        f"{_a('subject_kind')} AS subject_kind, {_a('subject_name')} AS subject_name, l.k AS subject_key, {_a('invoice')} AS invoice, "
        f"l.n AS employee_no, l.rep AS rep_no, {_a('ref')} AS ref "
        "FROM default.nodes AS n LEFT JOIN links AS l ON l.entry = replaceOne(n.id, 'entry:', '') WHERE n.origin = 'entry_parties'"
    )
    db.query(
        f"CREATE TABLE {DB}.persons ENGINE = MergeTree ORDER BY person_id AS "
        f"SELECT replaceOne(n.id, 'person:', '') AS person_id, {_a('employee_no')} AS employee_no, {_a('name')} AS name, {_a('title')} AS title, "
        f"{_a('department')} AS department, {_a('site')} AS site, {_a('manager')} AS manager, {_a('authority_role')} AS authority_role, "
        f"{_a('approval_limit')} AS approval_limit FROM default.nodes AS n WHERE n.origin = 'persons'"
    )
    # a subject's counts, total and dates are a measure over its entries
    db.query(
        f"CREATE TABLE {DB}.subjects ENGINE = MergeTree ORDER BY (subject_key, subject_kind) AS "
        "WITH m AS (SELECT p.subject_key AS k, p.subject_kind AS kind, count() AS entry_count, sum(e.amount) AS amount_total, "
        "  groupUniqArray(p.source) AS sources, min(e.posting_date) AS first_date, max(e.posting_date) AS last_date "
        f"  FROM {DB}.entry_parties AS p INNER JOIN {DB}.entries AS e ON e.entry_number = p.entry_number WHERE p.subject_key != '' GROUP BY k, kind) "
        f"SELECT replaceOne(n.id, 'party:', '') AS subject_key, {_a('subject_kind')} AS subject_kind, {_a('subject_name')} AS subject_name, "
        "m.entry_count AS entry_count, m.amount_total AS amount_total, m.sources AS sources, m.first_date AS first_date, m.last_date AS last_date, "
        f"{_a('registry_kind')} AS registry_kind, {_a('registry_id')} AS registry_id, toUInt8({_a('in_registry')}) AS in_registry "
        "FROM default.nodes AS n LEFT JOIN m ON m.k = replaceOne(n.id, 'party:', '') AND m.kind = n.attrs['subject_kind'] WHERE n.origin = 'subjects'"
    )
    made = ["entries", "ledger_lines", "entry_parties", "persons", "subjects"]
    if table_exists(db, "delegations"):
        db.query(
            f"CREATE TABLE {DB}.delegations ENGINE = MergeTree ORDER BY tuple() AS "
            # the register writes a person as "Name (p-00123)": the name is the person node's
            "SELECT concat(f.attrs['name'], ' (', replaceOne(g.src, 'person:', ''), ')') AS `from`, "
            "concat(o.attrs['name'], ' (', replaceOne(g.dst, 'person:', ''), ')') AS `to`, g.attrs['valid_from'] AS valid_from, "
            f"{_a('valid_to', 'g')} AS valid_to, g.value AS scope FROM default.edges AS g "
            "LEFT ANY JOIN (SELECT id, attrs FROM default.nodes WHERE origin = 'persons') AS f ON f.id = g.src "
            "LEFT ANY JOIN (SELECT id, attrs FROM default.nodes WHERE origin = 'persons') AS o ON o.id = g.dst WHERE g.origin = 'delegations'"
        )
        made.append("delegations")
    if table_exists(db, "opening_items"):
        cols = [r["name"] for r in rows(db, "SELECT name FROM system.columns WHERE database = 'default' AND table = 'opening_items' ORDER BY position")]
        sel = ", ".join("if(startsWith(g.dst, 'entry:'), replaceOne(g.dst, 'entry:', ''), '') AS settled_by" if c == "settled_by"
                        else f"g.attrs['{c}'] AS `{c}`" for c in cols)
        db.query(f"CREATE TABLE {DB}.opening_items ENGINE = MergeTree ORDER BY tuple() AS SELECT {sel} FROM default.edges AS g WHERE g.origin = 'opening_items'")
        made.append("opening_items")
    return made


def differences(db: chs.Session, table: str, columns: list[str]) -> dict:
    """Rows of `table` on `columns` (as text, arrays sorted) found on one side and not the other, counted with multiplicity."""
    types = {r["name"]: r["type"] for r in rows(db, f"SELECT name, type FROM system.columns WHERE database = 'default' AND table = '{table}'")}
    text = [f"toString(arraySort(`{c}`))" if types[c].startswith("Array") else f"toString(`{c}`)" for c in columns]
    key = "concat(" + ", '\\x1f', ".join(text) + ")" if len(text) > 1 else text[0]

    def side(d):
        return f"SELECT {key} AS rowtext, count() AS c FROM {d}.{table} GROUP BY rowtext"
    out = {"types": {}}
    theirs = {r["name"]: r["type"] for r in rows(db, f"SELECT name, type FROM system.columns WHERE database = '{DB}' AND table = '{table}'")}
    plain = lambda ty: ty.replace("LowCardinality(", "").replace(")", "") if ty.startswith("LowCardinality(") else ty  # noqa: E731
    for c in columns:
        if plain(types[c]) != plain(theirs.get(c, "missing")):
            out["types"][c] = f"{types[c]} vs {theirs.get(c, 'missing')}"
    for name, one, other in (("only_in_source", "default", DB), ("only_in_graph", DB, "default")):
        r = rows(db, f"SELECT sum(a.c - if(b.c > a.c, a.c, b.c)) AS n, any(a.rowtext) AS example FROM ({side(one)}) AS a "
                     f"LEFT JOIN ({side(other)}) AS b ON a.rowtext = b.rowtext WHERE a.c > b.c")[0]
        out[name] = int(r["n"] or 0)
        out[name.replace("only_in", "example")] = r["example"][:300] if out[name] else ""
    return out


# The results of S2-S5 are not facts of the case: the gate's run on the graph gets them as they are.
PIPELINE = ("flags", "hypotheses", "hypothesis_entries", "candidates", "actor_groups", "ranking", "request_plan", "unavailable",
            "branches", "branch_entries")


def _order(db: chs.Session, table: str) -> str:
    """The source table's sorting key: unordered reads in later stages follow it, so a rebuilt table keeps it."""
    key = rows(db, f"SELECT sorting_key AS k FROM system.tables WHERE database = 'default' AND name = '{table}'")
    return f"({key[0]['k']})" if key and key[0]["k"] else "tuple()"


def _cast(expr: str, typ: str) -> str:
    """A column written into attrs as text, read back as its own type (ClickHouse parses the text form of every type)."""
    return expr if typ in ("String", "LowCardinality(String)") else f"CAST({expr}, {typ!r})"


def _from_attrs(db: chs.Session, table: str, kind: str, special: dict[str, str], where: str = "", group: bool = False) -> None:
    """Rebuild `table` from the rows of `kind` (nodes or edges) whose origin is `table`: every column from attrs, except the ones in
    `special`, which are read from fields or edges. With `group`, one row per source row (an edge per person of a signal)."""
    cols = rows(db, f"SELECT name, type FROM system.columns WHERE database = 'default' AND table = '{table}' ORDER BY position")
    sel = []
    for c in cols:
        expr = special.get(c["name"]) or _cast(f"g.attrs['{c['name']}']", c["type"])
        sel.append(f"{('any(' + expr + ')') if group else expr} AS `{c['name']}`")
    db.query(f"CREATE TABLE {DB}.{table} ENGINE = MergeTree ORDER BY {_order(db, table)} AS SELECT {', '.join(sel)} "
             f"FROM default.{kind} AS g WHERE g.origin = '{table}' {where}" + (" GROUP BY g.rn" if group else ""))


def project_docs(db: chs.Session, cfg) -> list[str]:
    """After `project`: the documents (S6), the registers the gate reads, and person_roles, from the graph; S2-S5 results copied;
    interest_links derived from the rebuilt doc_links by S6's own code."""
    from auditclue import s6_read  # noqa: PLC0415 (S6 imports edges; keep this module free of the stage at import time)

    made = []
    db.query(f"CREATE TABLE {DB}.person_roles ENGINE = MergeTree ORDER BY (person_id, entry_number, role) AS "
             "SELECT replaceOne(src, 'person:', '') AS person_id, entry AS entry_number, CAST(role, 'LowCardinality(String)') AS role "
             "FROM default.edges WHERE origin = 'person_roles'")
    made.append("person_roles")
    pid = lambda f: f"if(startsWith({f}, 'person:'), replaceOne({f}, 'person:', ''), '')"  # noqa: E731
    specs = {
        "documents": ("nodes", {"document_id": "replaceOne(g.id, 'document:', '')"}, False),
        "doc_fields": ("edges", {"document_id": "g.document", "entry_number": "g.entry", "value": "g.value"}, False),
        "doc_roles": ("edges", {"document_id": "g.document", "entry_number": "g.entry", "person_id": pid("g.src")}, False),
        "doc_messages": ("edges", {"document_id": "g.document", "entry_number": "g.entry", "from_id": pid("g.src"), "to_id": pid("g.dst")}, False),
        "message_signals": ("edges", {"document_id": "g.document", "entry_number": "g.entry"}, True),
        "doc_links": ("edges", {"document_id": "g.document", "entry_number": "g.entry"}, False),
        "suppliers": ("nodes", {}, False),
        "item_master": ("nodes", {}, False),
        "disclosures": ("edges", {}, False),
        "management_targets": ("edges", {}, False),
    }
    for table, (kind, special, group) in specs.items():
        if table_exists(db, table):
            _from_attrs(db, table, kind, special, group=group)
            made.append(table)
    for table in PIPELINE:
        if table_exists(db, table):
            db.query(f"CREATE TABLE {DB}.{table} ENGINE = MergeTree ORDER BY {_order(db, table)} AS SELECT * FROM default.{table}")
    db.query(f"USE {DB}")
    try:
        s6_read._build_interest_links(db, cfg)
    finally:
        db.query("USE default")
    made.append("interest_links")
    return made
