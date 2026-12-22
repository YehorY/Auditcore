"""Whose account the pay goes to is what the bank's record says (docs/experiments/account_holder/PROTOCOL.md)."""

import gzip
import shutil
from pathlib import Path

import pytest

from auditclue import s3_hypotheses, s7_verify
from auditclue.case_config import load_case_config
from auditclue.ingest import open_db
from auditclue.pipeline import run_pipeline
from auditclue.sql import rows

S2 = Path(__file__).parent / "fixtures" / "s2"
ACCOUNT = "ACCT-777"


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
    run_pipeline("practice", ("S0", "S1", "S2", "S3", "S4", "S5", "S6"), cfg=cfg)
    db = open_db("practice")
    try:
        yield db, cfg
    finally:
        db.close()
        mp.undo()


def judge(case, holder, changed):
    """Three employees are paid into one account; `holder` = whom the bank's record names, `changed` = whom the change history names.
    Returns {person: set of evidence kinds} from the links between them, on their three leads."""
    db, cfg = case
    people = rows(db, "SELECT person_id AS id, name FROM persons ORDER BY id LIMIT 3")
    name = {p["id"]: p["name"] for p in people}
    ids = list(name)
    db.query("TRUNCATE TABLE interest_links")
    db.query("TRUNCATE TABLE doc_links")
    db.query("DELETE FROM flags WHERE rule_id = 'payroll_new_hire' AND detail = 'test'")
    entry = rows(db, "SELECT min(entry_number) AS e FROM entries")[0]["e"]
    for p in ids:
        db.query(f"INSERT INTO flags VALUES ('t:{p}', 'payroll_new_hire', 'ghost_payroll', 1, 'history', 'person', '{p}', '{entry}', 'test')")
        for q in ids:
            if p != q:
                db.query("INSERT INTO interest_links (person_id, person_name, subject_key, subject_name, link_type, value, household, payee_document, "
                         f"entry_number, person_document, in_subjects) VALUES ('{p}', '{name[p]}', lowerUTF8('{name[q]}'), '{name[q]}', 'account', "
                         f"'{ACCOUNT}', 0, 'doc-x', '{entry}', 'doc-y', 0)")
    for kind, who in (("account_holder", holder), ("bank_change_history", changed)):
        for i in who:
            db.query("INSERT INTO doc_links (document_id, entry_number, kind, link_type, value, value_key, name, name_key, party) VALUES "
                     f"('doc-b', '{entry}', '{kind}', 'account', '{ACCOUNT}', lowerUTF8('{ACCOUNT}'), '{name[ids[i]]}', lowerUTF8('{name[ids[i]]}'), 'staff')")
    s3_hypotheses.build_hypotheses(db)
    s7_verify.verify(db, cfg, "practice")
    found = rows(db, f"SELECT person_id AS p, groupUniqArray(toString(kind)) AS k FROM evidence WHERE field = 'account' AND person_id IN "
                     f"('{ids[0]}', '{ids[1]}', '{ids[2]}') GROUP BY p")
    kinds = {r["p"]: set(r["k"]) for r in found}
    return [kinds.get(p, set()) for p in ids]


def test_the_holder_the_bank_names_is_not_cleared_by_the_people_paid_into_the_account(case):
    # the change history puts both victims next to the account: they are not its holders, and not each other's thieves
    assert judge(case, holder=[0], changed=[1, 2]) == [{"supporting"}, {"counter"}, {"counter"}]


def test_without_a_holder_in_the_banks_record_the_change_history_speaks(case):
    clerk, victim, other = judge(case, holder=[], changed=[0])
    assert clerk == {"supporting"} and "counter" in victim and "counter" in other
