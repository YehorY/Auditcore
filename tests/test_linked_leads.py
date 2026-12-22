"""A link in the graph opens a lead (auditclue/linked_leads.py): only on somebody the company pays, only where no lead exists, never proof by itself."""

import gzip
import shutil
from pathlib import Path

import pytest

from auditclue import linked_leads
from auditclue.case_config import load_case_config
from auditclue.ingest import open_db
from auditclue.pipeline import run_pipeline
from auditclue.sql import rows

S2 = Path(__file__).parent / "fixtures" / "s2"
STAGES = ("S0", "S1", "S2", "S3", "S4", "S5", "S6", "S7")


@pytest.fixture(scope="module")
def case(tmp_path_factory):
    root = tmp_path_factory.mktemp("data")
    mp = pytest.MonkeyPatch()
    mp.setenv("AUDIT_CLUE_DATA_DIR", str(root))
    mp.delenv("AUDIT_CLUE_ENV_FILE", raising=False)
    folder = root / "practice"
    (folder / "raw").mkdir(parents=True)
    with open(S2 / "ledger.csv", "rb") as src, gzip.open(folder / "raw" / "ledger.csv.gz", "wb") as dst:
        shutil.copyfileobj(src, dst)
    for sub in ("records", "state", "documents"):
        shutil.copytree(S2 / sub, folder / sub)
    cfg = load_case_config("practice", S2 / "case.toml")
    run_pipeline("practice", STAGES, cfg=cfg)
    db = open_db("practice")
    try:
        yield db
    finally:
        db.close()
        mp.undo()


def _hide(db, hypothesis):
    """Pretend no rule had looked at this subject."""
    kind, subject = hypothesis.split(":", 1)
    db.query(f"ALTER TABLE flags DELETE WHERE subject_type = '{kind}' AND subject_id = '{subject}' SETTINGS mutations_sync = 1")
    linked_leads.build_hypotheses(db)


def test_a_linked_payee_without_a_lead_gets_one_over_all_its_entries(case):
    linked = {f"counterparty:{r['k']}" for r in rows(case, "SELECT subject_key AS k FROM interest_links WHERE in_subjects = 1")}
    leads = {r["h"] for r in rows(case, "SELECT hypothesis_id AS h FROM hypotheses")}
    target = sorted(linked & leads)[0]
    assert target not in {f"{s['subject_type']}:{s['subject_id']}" for s in linked_leads.linked_subjects(case)}  # it has a lead: nothing to open
    _hide(case, target)
    opened = {f"{s['subject_type']}:{s['subject_id']}" for s in linked_leads.open_leads(case)}
    assert target in opened
    lead = rows(case, f"SELECT rules, sources, max_level, entries FROM hypotheses WHERE hypothesis_id = '{target}'")[0]
    key = target.split(":", 1)[1]
    paid = rows(case, f"SELECT count() AS n FROM entry_parties WHERE subject_key = '{key}'")[0]["n"]
    # the only source is the documents, the same as the link evidence, so READY (two sources) is out of reach for the link alone
    assert lead == {"rules": ["linked_payee"], "sources": ["document"], "max_level": 2, "entries": paid}
    assert linked_leads.open_leads(case) == []  # opened once, not again


def test_nobody_is_opened_without_a_link_or_a_payment(case):
    names = {r["k"] for r in rows(case, "SELECT DISTINCT subject_key AS k FROM interest_links")}
    paid = {(r["t"], r["s"], r["k"]) for r in rows(case, f"SELECT DISTINCT subject_type AS t, subject_id AS s, key AS k FROM ({linked_leads.PAID})")}
    for r in rows(case, "SELECT DISTINCT subject_type AS t, subject_id AS s FROM flags WHERE rule_id = 'linked_payee'"):
        assert any(k in names for t, s, k in paid if (t, s) == (r["t"], r["s"]))
