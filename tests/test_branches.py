"""Branches: every entry belongs to one object; objects no rule touches get a lead; the branch axis orders leads."""

import gzip
import shutil
from pathlib import Path

import pytest

from auditclue.case_config import load_case_config
from auditclue.ingest import open_db
from auditclue.pipeline import run_pipeline
from auditclue.s4_prioritize import _score_hypotheses
from auditclue.sql import rows

S2 = Path(__file__).parent / "fixtures" / "s2"


@pytest.fixture(scope="module")
def branched(tmp_path_factory):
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
    cfg = load_case_config("practice", S2 / "case.toml")
    cfg = cfg.model_copy(update={"rules": {**cfg.rules, "uncovered_branch": {}, "uncovered_branch_people": {}},
                                 "prioritize": {**cfg.prioritize, "branch_axis": True}})
    run_pipeline("practice", ("S0", "S1", "S2", "S3", "S4"), cfg=cfg)
    db = open_db("practice")
    try:
        yield db
    finally:
        db.close()
        mp.undo()


def test_every_entry_has_exactly_one_object(branched):
    entries = rows(branched, "SELECT count() AS n FROM entries")[0]["n"]
    got = rows(branched, "SELECT count() AS n, uniqExact(entry_number) AS u, countIf(object = '' OR object = 'flow:<-') AS empty FROM branch_entries")[0]
    assert got == {"n": entries, "u": entries, "empty": 0}


def test_journals_are_branches_of_a_pair_of_accounts(branched):
    kinds = {r["entry_number"]: r["object"] for r in rows(branched, "SELECT entry_number, object FROM branch_entries WHERE entry_number IN ('E15', 'E19')")}
    assert kinds["E15"] == "flow:RENT 001 Rent<-ACCRUED 001 Accrued"  # an accrual names no party: its object is the pair of accounts
    assert kinds["E19"] == "staff:1004"


def test_scores_are_ranks_inside_one_kind(branched):
    got = rows(branched, "SELECT kind, min(score) AS lo, max(score) AS hi FROM branches GROUP BY kind HAVING count() > 1")
    assert got and all(0.0 <= r["lo"] <= r["hi"] <= 1.0 for r in got)


def test_only_objects_no_rule_touches_get_a_lead_through_their_largest_entry(branched):
    new = rows(branched, "SELECT f.entry_number AS e, be.object AS o FROM flags AS f INNER JOIN branch_entries AS be ON be.entry_number = f.entry_number "
                         "WHERE f.rule_id LIKE 'uncovered_branch%'")
    assert new
    touched = {r["o"] for r in rows(branched, "SELECT DISTINCT be.object AS o FROM flags AS f INNER JOIN branch_entries AS be "
                                              "ON be.entry_number = f.entry_number WHERE f.rule_id NOT LIKE 'uncovered_branch%'")}
    assert not {r["o"] for r in new} & touched
    assert len({r["o"] for r in new}) == len(new)  # one entry per object
    largest = {r["o"]: r["e"] for r in rows(branched, "SELECT object AS o, argMax(entry_number, (toFloat64(amount), entry_number)) AS e FROM branch_entries "
                                                      "INNER JOIN entries USING entry_number GROUP BY object")}
    assert all(largest[r["o"]] == r["e"] for r in new)


def _hyp(i, points):
    return {"hypothesis_id": f"h{i}", "points": points, "exposure": 1000.0, "linked": 0, "sources": 1, "rules": 1, "flags": 1, "declared": 0,
            "l2_rules": 1, "l3_rules": 0, "schemes": ["s"]}


def test_the_axis_lifts_an_unusual_branch_and_changes_nothing_when_all_are_alike():
    hyps = [_hyp(i, 3) for i in range(20)]
    tiers, rel, params = {h["hypothesis_id"]: "grey" for h in hyps}, {h["hypothesis_id"]: 1.0 for h in hyps}, {"method": "hybrid_topsis_wpm"}
    flat, _, _ = _score_hypotheses(hyps, tiers, rel, params, branch={h["hypothesis_id"]: 0.5 for h in hyps})
    assert len(set(flat.values())) == 1
    lifted, result, bounds = _score_hypotheses(hyps, tiers, rel, params, branch={"h7": 0.95})
    assert max(lifted, key=lifted.get) == "h7" and "branch" in result.used and len(bounds[0]) == 5
