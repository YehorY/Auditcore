"""No manager in the personnel file is a sign of a ghost, unless people report to that person (docs/experiments/no_manager/PROTOCOL.md)."""

import gzip
import shutil
from pathlib import Path

from auditclue.case_config import load_case_config
from auditclue.ingest import open_db
from auditclue.pipeline import run_pipeline
from auditclue.s7_verify import _document_facts
from auditclue.sql import rows

S2 = Path(__file__).parent / "fixtures" / "s2"


def test_the_head_of_the_company_is_no_ghost(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIT_CLUE_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("AUDIT_CLUE_ENV_FILE", raising=False)
    folder = tmp_path / "practice"
    (folder / "raw").mkdir(parents=True)
    with open(S2 / "ledger.csv", "rb") as src, gzip.open(folder / "raw" / "ledger.csv.gz", "wb") as dst:
        shutil.copyfileobj(src, dst)
    for sub in ("records", "state", "documents"):
        shutil.copytree(S2 / sub, folder / sub)
    cfg = load_case_config("practice", S2 / "case.toml")
    run_pipeline("practice", ("S0", "S1", "S2", "S3", "S4", "S5", "S6"), cfg=cfg)
    db = open_db("practice")
    try:
        head, ghost, other = [r["p"] for r in rows(db, "SELECT person_id AS p FROM persons ORDER BY p LIMIT 3")]
        db.query(f"ALTER TABLE persons UPDATE manager = if(person_id = '{other}', '{head}', '') WHERE 1 SETTINGS mutations_sync = 1")
        for i, (person, manager) in enumerate(((head, "None recorded"), (ghost, "None recorded"), (other, "Somebody"))):
            for field, value in (("Person ID", person), ("Manager", manager)):
                db.query("INSERT INTO doc_fields (document_id, entry_number, kind, section, row, field, value) VALUES "
                         f"('doc-m{i}', 'E{i}', 'personnel_file', '', 0, '{field}', '{value}')")
        facts = _document_facts(db, cfg.verify, {f"E{i}": {f"person:{p}"} for i, p in enumerate((head, ghost, other))}, {})
        assert {f["h"] for f in facts if f["field"] == "no_manager"} == {f"person:{ghost}"}
    finally:
        db.close()
