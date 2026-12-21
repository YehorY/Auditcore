"""The second gate path: frauds on the reported result. Each case is one small company with journals that raise profit."""

import gzip
import json
import shutil
from pathlib import Path

import pytest

from auditclue.accomplices import followups
from auditclue.case_config import load_case_config
from auditclue.ingest import open_db
from auditclue.pipeline import run_pipeline
from auditclue.result_route import decisive
from auditclue.sql import rows

S2 = Path(__file__).parent / "fixtures" / "s2"
HEADER = ("Entry number,Line,Line ID,Parent line ID,Posting date,Source,Document number,Memo,Account,Debit,Credit,"
          "Preparer,Approver,Status,Company,Company code,Preparer ID,Approver ID\n")
NAMES = {"p-001": "Ann Clerk", "p-002": "Bob Controller", "p-003": "Gil Ledger", "p-004": "Erin Owner"}


def journal(entry, day, debit, credit, amount, preparer="p-001", approver="p-002", memo="Transfer of costs to property"):
    return "".join(
        f"{entry},{i},L-{entry}{i},L-{entry}{i},{day},General,{entry},{memo},{account},{d},{c},"
        f"{NAMES[preparer]},{NAMES[approver]},posted,Example Co,EX1,{preparer},{approver}\n"
        for i, (account, d, c) in enumerate(((debit, f"{amount:.2f}", ""), (credit, "", f"{amount:.2f}")), 1))


def voucher(preparer="p-001", approver="p-002", reason="None recorded", route="workflow"):
    return (f"Record,Journal voucher\nReason,{reason}\nPrepared by,{NAMES[preparer]} ({preparer})\n"
            f"Approved by,{NAMES[approver]} ({approver})\nApproval route,{route}\n")


@pytest.fixture
def company(tmp_path, monkeypatch):
    """company(ledger, packets, targets) runs S0-S7; packets: entry -> {filename: text}; messages go straight into doc_messages."""
    monkeypatch.setenv("AUDIT_CLUE_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("AUDIT_CLUE_ENV_FILE", raising=False)

    def build(ledger, packets, targets=(), messages=()):
        case = tmp_path / "practice"
        (case / "raw").mkdir(parents=True)
        (case / "raw" / "ledger.csv.gz").write_bytes(gzip.compress((HEADER + SALE + ledger).encode("utf-8")))
        shutil.copytree(S2 / "records", case / "records")
        if targets:
            (case / "records" / "management_targets").mkdir()
            (case / "records" / "management_targets" / "all.csv").write_text(
                "Record,Management targets\n\nEmployee,Person ID,Period,Metric,Target,Reported\n"
                + "".join(f"{NAMES[p]},{p},FY2025,Margin,{t},{r}\n" for p, t, r in targets), encoding="utf-8")
        (case / "state").mkdir()
        (case / "documents").mkdir()
        log = []
        for entry, files in packets.items():
            docs = []
            for i, (name, text) in enumerate(files.items()):
                doc = f"doc-{entry}{i}"
                (case / "documents" / f"{doc}__{name}").write_text(text, encoding="utf-8")
                docs.append({"document_id": doc, "filename": name, "content_type": "text/csv"})
            log.append(json.dumps({"entry_ids": [entry], "units": 1, "documents": docs, "unavailable": []}))
        (case / "state" / "pbc.jsonl").write_text("\n".join(log) + "\n", encoding="utf-8")
        cfg = load_case_config("practice", S2 / "case.toml").model_copy(update={"min_parse_rate": 0.0})  # memo patterns do not matter here
        run_pipeline("practice", cfg=cfg)
        if messages:
            db = open_db("practice")
            try:
                for i, (entry, sender, to, at, body) in enumerate(messages):
                    doc = f"doc-{entry}0"
                    db.query(f"INSERT INTO doc_messages VALUES ('{doc}', '{entry}', {i}, '{NAMES[sender]} ({sender})', '{sender}', "
                             f"'{NAMES[to]} ({to})', '{to}', '{at}', 'close', '{body}')")
                    db.query(f"INSERT INTO doc_roles (document_id, entry_number, person_id, person_name, role, kind) VALUES "
                             f"('{doc}', '{entry}', '{sender}', '{NAMES[sender]}', 'message from', 'entry_correspondence')")
            finally:
                db.close()
            run_pipeline("practice", ("S7",), cfg=cfg)
        db = open_db("practice")
        try:
            states = {r["person_id"]: r["state"] for r in rows(db, "SELECT person_id, state FROM findings WHERE has(basis, 'reported_result') OR state != 'SUSPICION'")}
            flags = [r["e"] for r in rows(db, "SELECT entry_number AS e FROM flags WHERE rule_id = 'result_lifted_by_journal' ORDER BY e")]
        finally:
            db.close()
        return states, flags
    return build


ASSET, COST = "FIXED ASSET 001 Property and equipment", "OFFICE 001 Office and supplies"
# 10,000 of revenue, so that a target given as a ratio can be compared with an entry
SALE = journal("S01", "02/10/2025", "AR 001 Accounts receivable", "SERVICE REVENUE 001 Product sales", 10000, memo="Sale").replace(",General,", ",Sales,")
ONE = journal("E01", "03/28/2025", ASSET, COST, 1500)


def test_rule_flags_only_journals_that_raise_profit_without_a_reversal(company):
    ledger = (ONE
              + journal("E03", "01/31/2025", COST, "ACCRUED 001 Accrued expenses", 700, memo="Accrual - office 2025-01")
              + journal("E04", "02/03/2025", "ACCRUED 001 Accrued expenses", COST, 700, memo="Reversal of E03 accrual - office")
              + journal("E05", "02/05/2025", "CASH 001 Cash", COST, 90, memo="Accrual - refund")
              + journal("E06", "02/06/2025", "RENT 001 Rent", COST, 80, memo="Reclass office per account review"))
    assert company(ledger, {})[1] == ["E01"]


def test_the_one_who_asked_for_it_is_strong_and_the_one_who_posted_is_not(company):
    """Gil names the amount before posting; Ann posts and Bob approves in the ordinary chain. Gil met his own target narrowly."""
    states, _ = company(ONE, {"E01": {"journal_voucher-1.csv": voucher(reason="per instruction")}}, [("p-003", "24.00", "24.60")],
                        [("E01", "p-003", "p-001", "2025-03-26 18:40", "Book 1,500.00 to property. Do not wait for support."),
                         ("E01", "p-001", "p-003", "2025-03-27 11:30", "Is there an invoice behind the 1,500.00?")])
    assert states == {"p-003": "STRONG_CANDIDATE"}


def test_an_ordinary_approver_with_a_target_is_not_enough(company):
    assert company(ONE, {"E01": {"journal_voucher-1.csv": voucher()}}, [("p-002", "24.00", "24.60")])[0] == {}


@pytest.mark.parametrize(("targets", "expected"), [([("p-002", "24.00", "24.60")], {"p-002": "STRONG_CANDIDATE"}), ([("p-002", "24.00", "40.00")], {}), ([], {})])
def test_own_act_needs_a_motive(company, targets, expected):
    """Bob prepared and approved the entry alone. One entry needs a target that would have been missed without it."""
    ledger = journal("E01", "03/28/2025", ASSET, COST, 1500, preparer="p-002")
    assert company(ledger, {"E01": {"journal_voucher-1.csv": voucher("p-002", "p-002")}}, targets)[0] == expected


def test_the_same_act_twice_is_a_motive_but_never_ready(company):
    ledger = journal("E01", "03/28/2025", ASSET, COST, 1500, preparer="p-002") + journal("E02", "06/27/2025", ASSET, COST, 2500, preparer="p-002")
    packets = {e: {f"journal_voucher-{e[1:]}.csv": voucher("p-002", "p-002")} for e in ("E01", "E02")}
    assert company(ledger, packets, [("p-002", "24.00", "24.60")])[0] == {"p-002": "STRONG_CANDIDATE"}


def test_a_supporting_document_closes_the_question(company):
    """The honest twin: the same journal, alone, with a target, but the asset record is there."""
    ledger = journal("E01", "03/28/2025", ASSET, COST, 1500, preparer="p-002")
    packet = {"E01": {"journal_voucher-1.csv": voucher("p-002", "p-002"), "asset_record-1.csv": "Record,Asset record\nAsset,FA-1\n"}}
    assert company(ledger, packet, [("p-002", "24.00", "24.60")])[0] == {}


@pytest.mark.parametrize(("changed_by", "expected"), [("p-004", {"p-004": "STRONG_CANDIDATE"}), ("p-003", {})])
def test_a_count_changed_after_the_count(company, changed_by, expected):
    """Gil counted. Erin raising the figure later is the act; Gil correcting his own sheet is not. Approver and clerk stay clear."""
    ledger = journal("E01", "12/31/2025", "INVENTORY 001 Inventory", "INVENTORY ADJ 001 Stock count variance", 900, memo="Stock count adjustment Q4")
    packet = {"E01": {
        "journal_voucher-1.csv": voucher(),
        "stock_count_sheet-Q4.csv": "Record,Stock count sheet\nCounted by,Gil Ledger (p-003)\n",
        "entry_change_history-1.csv": "Record,Change history about a ledger entry\n\nChanged at,Changed by,Record,Record type,Field,Old value,New value\n"
                                      f"2026-01-03 19:12,{NAMES[changed_by]} ({changed_by}),SC-Q4,stock_count,counted_quantity S-1,130,1930\n"}}
    states, flags = company(ledger, packet, [(p, "22.00", "22.40") for p in ("p-001", "p-002", "p-003", "p-004")])
    assert flags == ["E01"] and states == expected


@pytest.mark.parametrize(("what", "target", "reported", "effect", "expected"), [
    ("Operating profit 2025-Q3", 2_100_000, 2_180_000, 90_000, True),    # the entry is larger than the margin
    ("Operating profit 2025-Q3", 2_100_000, 2_180_000, 70_000, False),   # met without it
    ("Operating margin percent FY2025", 24.0, 24.6, 30_000, True),       # 3% of revenue against a margin of 2.5% of the target
    ("Operating margin percent FY2025", 24.0, 24.6, 20_000, False),
    ("Earnings per share cents FY2025", 31.0, 31.4, 20_000, True),
    ("Margin", 24.0, 40.0, 20_000, False)])                              # no unit named: an entry above the figure means it is no money
def test_a_target_is_a_motive_only_if_it_fails_without_the_entry(what, target, reported, effect, expected):
    assert decisive(what, target, reported, effect, revenue=1_000_000) is expected


def test_the_mark_of_an_accomplice_changes_no_state(company):
    """As above, but Ann posts without asking: she is marked as a possible accomplice and still has no READY or STRONG."""
    states, _ = company(ONE, {"E01": {"journal_voucher-1.csv": voucher(reason="per instruction")}}, [("p-003", "24.00", "24.60")],
                        [("E01", "p-003", "p-001", "2025-03-26 18:40", "Book 1,500.00 to property. Do not wait for support.")])
    db = open_db("practice")
    try:
        marks = rows(db, "SELECT person_id, source_id, entries FROM accomplices")
    finally:
        db.close()
    assert states == {"p-003": "STRONG_CANDIDATE"}
    assert marks == [{"person_id": "p-001", "source_id": "p-003", "entries": ["E01"]}]


def asked(held, allowed=None):
    db = open_db("practice")
    try:
        return [(f["person_id"], f["entry_number"]) for f in followups(db, held, allowed)]
    finally:
        db.close()


def test_followup_asks_for_one_more_entry_of_the_same_scheme_and_then_stops(company):
    """Ann posted E01 for Gil without asking. E02 and E04 are of the same proven lead and hers, E03 is Erin's, E05 her other work."""
    ledger = (ONE + journal("E02", "06/27/2025", ASSET, COST, 2500) + journal("E03", "09/26/2025", ASSET, COST, 9000, preparer="p-004")
              + journal("E04", "11/27/2025", ASSET, COST, 700) + journal("E05", "01/31/2025", COST, "ACCRUED 001 Accrued expenses", 8000, memo="Accrual"))
    company(ledger, {"E01": {"journal_voucher-1.csv": voucher(reason="per instruction")}}, [("p-003", "24.00", "24.60")],
            [("E01", "p-003", "p-001", "2025-03-26 18:40", "Book 1,500.00 to property. Do not wait for support.")])
    assert asked({"E01"}) == [("p-001", "E02")]
    assert asked({"E01"}, allowed={"E04", "E05"}) == [("p-001", "E04")]
    assert asked({"E01", "E04"}) == []


def test_followup_for_the_one_who_only_passed_it_on(company):
    """Gil told Erin, Erin told Ann, Ann asked Erin. Erin prepared nothing: the next entry is one by Ann, the same hands."""
    ledger = ONE + journal("E02", "06/27/2025", ASSET, COST, 2500) + journal("E03", "09/26/2025", ASSET, COST, 9000, preparer="p-003")
    company(ledger, {"E01": {"journal_voucher-1.csv": voucher(reason="per instruction")}}, [("p-003", "24.00", "24.60")],
            [("E01", "p-003", "p-004", "2025-03-26 18:40", "Book 1,500.00 to property."), ("E01", "p-004", "p-001", "2025-03-27 09:00", "Please post it."),
             ("E01", "p-001", "p-004", "2025-03-27 11:30", "Is there an invoice?")])
    assert asked({"E01"}) == [("p-004", "E02")]
