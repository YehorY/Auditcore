"""The edge table (docs/experiments/edge_model/PROTOCOL.md, step 1a): every row of every source is in it, nothing points nowhere, and a loss is caught."""

import gzip
import shutil
from pathlib import Path

import pytest

from auditclue import edges, graph_views, patterns, s2_rules, s7_verify
from auditclue.case_config import load_case_config
from auditclue.ingest import open_db
from auditclue.pipeline import run_pipeline
from auditclue.sql import rows

S2 = Path(__file__).parent / "fixtures" / "s2"


@pytest.fixture(scope="module")
def graph(tmp_path_factory):
    root = tmp_path_factory.mktemp("data")
    mp = pytest.MonkeyPatch()
    mp.setenv("AUDIT_CLUE_DATA_DIR", str(root))
    mp.delenv("AUDIT_CLUE_ENV_FILE", raising=False)
    case = root / "practice"
    (case / "raw").mkdir(parents=True)
    with open(S2 / "ledger.csv", "rb") as src, gzip.open(case / "raw" / "ledger.csv.gz", "wb") as dst:
        shutil.copyfileobj(src, dst)
    for sub in ("records", "state", "documents"):
        shutil.copytree(S2 / sub, case / sub)
    run = run_pipeline("practice", ("S0", "S1", "S2", "S3", "S4", "S5", "S6", "S7"), cfg=load_case_config("practice", S2 / "case.toml"))
    db = open_db("practice")
    try:
        yield db, run
    finally:
        db.close()
        mp.undo()


def test_every_row_is_in_the_graph_and_nothing_points_nowhere(graph):
    db, _ = graph
    cov = edges.coverage(db)
    assert cov["lost_rows"] == 0 and cov["dangling"] == {} and cov["unmapped_tables"] == []
    assert {"ledger_lines", "entry_parties", "person_roles", "documents", "doc_fields", "doc_roles"} <= set(cov["tables"])
    assert {r["layer"] for r in cov["edges"]} >= {"money", "authority", "document"}


def test_a_ledger_line_is_one_money_edge_in_its_direction(graph):
    db, _ = graph
    got = rows(db, "SELECT src, dst, role, amount FROM edges WHERE origin = 'ledger_lines' AND entry = 'E15' ORDER BY role")
    lines = rows(db, "SELECT count() AS n FROM ledger_lines WHERE entry_number = 'E15'")[0]["n"]
    assert len(got) == lines
    assert {(g["role"], g["src"] if g["role"] == "credit" else g["dst"]) for g in got} == {
        ("credit", "account:ACCRUED 001 Accrued"), ("debit", "account:RENT 001 Rent")}
    assert all(g[("dst" if g["role"] == "credit" else "src")] == "entry:E15" for g in got)


def test_who_did_what_and_what_documents_say_are_edges_of_their_layers(graph):
    db, _ = graph
    roles = rows(db, "SELECT count() AS n FROM edges WHERE layer = 'authority' AND origin = 'person_roles'")[0]["n"]
    assert roles == rows(db, "SELECT count() AS n FROM person_roles")[0]["n"]
    fields = rows(db, "SELECT count() AS n FROM edges WHERE layer = 'document' AND startsWith(role, 'states:')")[0]["n"]
    assert fields == rows(db, "SELECT count() AS n FROM doc_fields")[0]["n"]


def test_the_check_runs_in_s6_and_catches_a_lost_row(graph):
    db, run = graph
    import json
    s6 = json.loads((run.path / "S6.summary.json").read_text())
    assert next(c for c in s6["checks"] if c["name"] == "graph_keeps_every_row")["ok"]
    db.query("CREATE TABLE some_new_register (x String) ENGINE = MergeTree ORDER BY x")
    db.query("INSERT INTO some_new_register VALUES ('a')")
    db.query("ALTER TABLE edges_books DELETE WHERE origin = 'ledger_lines' AND entry = 'E15' SETTINGS mutations_sync = 1")
    try:
        cov = edges.coverage(db)
        assert cov["tables"]["ledger_lines"]["lost"] == rows(db, "SELECT count() AS n FROM ledger_lines WHERE entry_number = 'E15'")[0]["n"]
        assert cov["unmapped_tables"] == ["some_new_register"]
        # a register citing an entry the ledger does not hold is kept as an edge and reported, not an error of the build
        db.query("INSERT INTO edges_books (src, dst, layer, role, origin, rn) VALUES ('party:x', 'entry:NOPE', 'registry', 'opening_receivable', 'opening_items', 999999)")
        cov = edges.coverage(db)
        assert cov["cites_missing"]["opening_items -> entry"]["example"] == "entry:NOPE" and cov["dangling"] == {}
    finally:
        db.query("DROP TABLE some_new_register")
        edges.build_books(db)


def test_the_rules_give_the_same_flags_on_tables_rebuilt_from_the_graph(graph):
    """Step 1b: the tables the rules read, rebuilt from nodes and edges alone, equal the source tables, and every rule flags the same
    (rule, subject, entry) on them."""
    db, _ = graph
    cfg = load_case_config("practice", S2 / "case.toml")
    made = graph_views.project(db)
    for table in made:
        cols = [r["name"] for r in rows(db, f"SELECT name FROM system.columns WHERE database = 'default' AND table = '{table}' ORDER BY position")]
        assert graph_views.differences(db, table, cols) == {"types": {}, "only_in_source": 0, "example_source": "",
                                                            "only_in_graph": 0, "example_graph": ""}, table
    flags = lambda: {(r["rule_id"], r["subject_id"], r["entry_number"]) for r in rows(db, "SELECT rule_id, subject_id, entry_number FROM flags")}  # noqa: E731
    source = flags()
    db.query(f"USE {graph_views.DB}")
    try:
        s2_rules.run_rules(db, cfg)
        projected = flags()
    finally:
        db.query("USE default")
    assert source and projected == source


def _same(db, table):
    cols = [r["name"] for r in rows(db, f"SELECT name FROM system.columns WHERE database = 'default' AND table = '{table}' ORDER BY position")]
    return graph_views.differences(db, table, cols)


def test_the_gate_gives_the_same_evidence_and_findings_on_the_graph(graph):
    """Step 1c-i: the document tables and registers rebuilt from the graph equal the source, and the gate run on them writes the same
    evidence and findings, row for row."""
    db, _ = graph
    cfg = load_case_config("practice", S2 / "case.toml")
    graph_views.project(db)
    made = graph_views.project_docs(db, cfg)
    clean = {"types": {}, "only_in_source": 0, "example_source": "", "only_in_graph": 0, "example_graph": ""}
    assert {t: _same(db, t) for t in made} == {t: clean for t in made}
    db.query(f"USE {graph_views.DB}")
    try:
        s7_verify.verify(db, cfg, "practice")
    finally:
        db.query("USE default")
    for table in ("evidence", "findings", "accomplices"):
        assert _same(db, table) == clean, table
    assert rows(db, "SELECT count() AS n FROM findings")[0]["n"] > 0


def test_interest_links_as_patterns_find_the_same_links(graph):
    """Step 1c-ii: the interest links written as path patterns over the graph are the links S6 builds."""
    db, _ = graph
    got = {(r["person"], r["subject_key"], r["link_type"], r["household"]) for r in rows(
        db, f"SELECT person, subject_key, link_type, toUInt8(max(household)) AS household FROM ({patterns.interest_links_sql()}) "
            "GROUP BY person, subject_key, link_type")}
    want = {(r["person_id"], r["subject_key"], r["link_type"], r["household"])
            for r in rows(db, "SELECT person_id, subject_key, link_type, household FROM interest_links")}
    assert want and got == want


def test_a_pattern_must_be_one_connected_path():
    broken = patterns.Pattern("x", (patterns.Step("1", {"A": "e.src"}), patterns.Step("1", {"B": "e.dst"})))
    with pytest.raises(ValueError, match="shares no variable"):
        patterns.compile_pattern(broken)
