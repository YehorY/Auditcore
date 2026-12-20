"""The second path through the S7 gate: frauds on the reported result, where no money reaches the person.

The first path asks "whose account did it go to". Costs booked as assets, released reserves and counts raised on paper have no such
account, so this path asks three other things about a journal that raised profit (S2 rule `result_lifted_by_journal`):

    contradiction  the event has no independent trace: the voucher came with no supporting document, or a counted quantity was
                   changed by somebody who was not the counter
    own act        the person made it happen: changed the count; was the first to name the amount in writing before it was posted;
                   prepared and approved the entry alone; or approved it on the override route
    motive         a target of their own would have been missed without these entries; or they did the same on two entries

All three are needed. Approving in the ordinary chain is not an own act, and neither is posting what somebody else asked for.
The path never gives READY: without a benefit a wrong accusation is too easy, so the best state is STRONG_CANDIDATE and a person
decides. Everything is read by parsers; no LLM.
"""

import re
from collections import defaultdict

from chdb import session as chs

from auditclue.sql import quote, rows, table_exists

RULE = "result_lifted_by_journal"
MIN_REPEAT = 2


def _pid(text: str) -> str:
    m = re.search(r"p-\d+", text or "")
    return m.group(0) if m else ""


def _numbers(text: str) -> set[float]:
    return {float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", text or "") if x.strip(",")}


def _number(text: str) -> float | None:
    found = re.search(r"-?\d[\d,]*(?:\.\d+)?", text or "")
    return float(found.group(0).replace(",", "")) if found else None


def targets_met(db: chs.Session) -> dict[str, list[tuple[str, float, float]]]:
    """person -> (what, target, reported) for the own targets they met: the target register and paid incentive statements."""
    found: list[tuple[str, str, float | None, float | None]] = []
    if table_exists(db, "management_targets"):
        for r in rows(db, "SELECT * FROM management_targets"):
            found.append((r.get("person_id", ""), f"{r.get('metric', '')} {r.get('period', '')}".strip(), _number(r.get("target", "")), _number(r.get("reported", ""))))
    statement: dict[tuple[str, str, int], dict[str, str]] = defaultdict(dict)
    owner: dict[str, str] = {}
    for r in rows(db, "SELECT document_id, section, row, field, value FROM doc_fields WHERE kind IN ('incentive_statement', 'bonus_plan_statement')"):
        if r["section"] == "" and r["field"] == "Person ID":
            owner[r["document_id"]] = r["value"]
        else:
            statement[(r["document_id"], r["section"], r["row"])][r["field"]] = r["value"]
    for (doc, _, _), f in sorted(statement.items()):
        if (_number(f.get("Payout", "")) or 0) > 0:
            found.append((owner.get(doc, ""), f"incentive plan {f.get('Period', '')}".strip(), _number(f.get("Target", "")), _number(f.get("Booked", ""))))
    out: dict[str, list[tuple[str, float, float]]] = defaultdict(list)
    for person, what, target, reported in found:
        if person and target and target > 0 and reported is not None and reported >= target:
            out[person].append((what, target, reported))
    return out


def decisive(what: str, target: float, reported: float, effect: float, revenue: float) -> bool:
    """Would the target have been missed without entries that raised profit by `effect`? A money target compares directly. A ratio
    (percent, per share) moves at least in proportion to effect / revenue, since profit is below revenue: this understates the
    effect, so it can miss a motive but not invent one. An entry larger than the whole figure shows that the figure is no money."""
    if effect > reported or re.search(r"percent|%|cents|per share|ratio", what, re.I):
        return revenue > 0 and effect / revenue >= (reported - target) / target
    return effect >= reported - target


def examine(db: chs.Session, params: dict, kinds_by_entry: dict[str, set[str]]) -> tuple[list[dict], dict[tuple[str, str], str]]:
    """(facts for the evidence table, {(hypothesis, person): why the three parts are there})."""
    cfg = params.get("result_route", {})
    if not cfg.get("enabled", False):
        return [], {}
    entry_of: dict[str, tuple[str, float, str]] = {}  # entry -> (hypothesis, amount, posting date)
    for r in rows(db, "SELECT concat(f.subject_type, ':', f.subject_id) AS h, f.entry_number AS e, toFloat64(en.amount) AS a, toString(en.posting_date) AS d "
                      f"FROM flags AS f INNER JOIN entries AS en ON en.entry_number = f.entry_number WHERE f.rule_id = {quote(RULE)} ORDER BY e"):
        entry_of[r["e"]] = (r["h"], r["a"], r["d"])
    held = {e for e in entry_of if "journal_voucher" in kinds_by_entry.get(e, set())}
    if not held:
        return [], {}
    inside = ", ".join(quote(e) for e in sorted(held))
    voucher: dict[str, dict[str, str]] = defaultdict(dict)
    counter: dict[str, str] = {}
    changes: dict[tuple[str, str, str, int], dict[str, str]] = defaultdict(dict)
    for r in rows(db, f"SELECT document_id, entry_number, kind, section, row, field, value FROM doc_fields WHERE entry_number IN ({inside}) "
                      "AND kind IN ('journal_voucher', 'stock_count_sheet', 'entry_change_history') ORDER BY document_id, section, row, field"):
        if r["kind"] == "journal_voucher" and r["section"] == "":
            voucher[r["entry_number"]].update({r["field"]: r["value"], "document": r["document_id"]})
        elif r["kind"] == "stock_count_sheet" and r["field"] == "Counted by":
            counter[r["entry_number"]] = _pid(r["value"])
        elif r["kind"] == "entry_change_history" and r["section"]:
            changes[(r["entry_number"], r["document_id"], r["section"], r["row"])][r["field"]] = r["value"]

    facts: list[dict] = []
    contradicted: dict[str, str] = {}
    acts: dict[tuple[str, str], dict[str, str]] = defaultdict(dict)  # (hypothesis, person) -> entry -> act

    def fact(entry, person, level, summary, document, field):
        facts.append({"h": entry_of[entry][0], "person": person, "kind": "supporting", "source": "document", "level": level,
                      "summary": summary, "entry": entry, "document": document, "field": field})

    for (entry, doc, _, _), c in sorted(changes.items()):
        who = _pid(c.get("Changed by", ""))
        if c.get("Record type") == "stock_count" and c.get("Field", "").startswith("counted_quantity") and who and who != counter.get(entry, ""):
            said = f"{c['Field']} changed from {c.get('Old value', '')} to {c.get('New value', '')} by {who}, not the counter"
            contradicted.setdefault(entry, said)
            acts[(entry_of[entry][0], who)].setdefault(entry, said)
            fact(entry, who, 3, said, doc, "count_changed")
    support = set(cfg.get("support_kinds", []))
    for entry in sorted(held - set(contradicted)):
        if not kinds_by_entry[entry] & support:
            said = f"voucher without any supporting document (reason given: {voucher[entry].get('Reason', '') or 'none'})"
            contradicted[entry] = said
            fact(entry, "", 2, said, voucher[entry].get("document", ""), "unsupported_journal")

    first: dict[str, tuple[str, str]] = {}  # entry -> (sender, when) of the first message naming its amount before it was posted
    for r in rows(db, f"SELECT entry_number, from_id, sent_at, body FROM doc_messages WHERE entry_number IN ({inside}) ORDER BY entry_number, sent_at, row"):
        _, amount, posted = entry_of[r["entry_number"]]
        if r["entry_number"] not in first and r["from_id"] and r["sent_at"][:10] <= posted and round(amount, 2) in _numbers(r["body"]):
            first[r["entry_number"]] = (r["from_id"], r["sent_at"])
    for entry in sorted(contradicted):
        h, amount, _ = entry_of[entry]
        v = voucher[entry]
        if contradicted[entry].startswith("counted_quantity"):
            continue  # the act is the change itself; whoever keyed or approved the adjustment trusted the sheet
        if entry in first:
            acts[(h, first[entry][0])].setdefault(entry, f"named the amount {amount:,.2f} in writing on {first[entry][1]}, before it was posted")
            continue  # somebody asked for it: preparer and approver acted on that
        approver, preparer = _pid(v.get("Approved by", "")), _pid(v.get("Prepared by", ""))
        if approver and approver == preparer:
            acts[(h, approver)].setdefault(entry, "prepared and approved the entry alone")
        elif approver and v.get("Approval route", "") == "override":
            acts[(h, approver)].setdefault(entry, "approved the entry on the override route")

    targets = targets_met(db)
    revenue = rows(db, "SELECT sum(toFloat64(amount)) AS a FROM entries WHERE source = 'Sales'")[0]["a"] or 0.0
    verdict = {}
    for (h, person), done in sorted(acts.items()):
        effect = sum(entry_of[e][1] for e in done)
        motive = next((f"own target {what} {target:,.2f}, reported {reported:,.2f}: missed without these {effect:,.2f}"
                       for what, target, reported in targets.get(person, []) if decisive(what, target, reported, effect, revenue)), "")
        motive = motive or (f"the same on {len(done)} entries" if len(done) >= MIN_REPEAT else "")
        if motive:
            entry = sorted(done)[0]
            verdict[(h, person)] = f"{contradicted[entry]}; own act: {done[entry]}; motive: {motive}"
    return facts, verdict
