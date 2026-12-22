"""Possible accomplices: suspicion spreads from a proven person along instructions, not to everybody nearby.

Sharing entries with a culprit says nothing: the clerk who keyed the invoices and the approver of the whole department share them
too. What tells is the direction. Starting from a person the gate has already proven, on the entries cited for them:

    edge       the source wrote to Q about the entry
    carried    Q prepared the entry, or wrote about it to a third person afterwards (relayed the instruction)
    quenched   Q asked the sender a question about it afterwards: "is there an invoice behind this?"

Listed in the S7 summary with `[verify.accomplices] enabled`. In ordinary work half of the people who get a message also carry it out without a
question (docs/experiments/accomplices/RESULTS.md), so the chain itself is no sign of guilt: the mark means "carried out an entry the
gate has proven fraudulent, on a written instruction, without a question" and tells the auditor whom to ask first.

Whoever carried it out without asking is marked and becomes a source in turn, on the same entries. There is no threshold. The mark
is a note for the reader in a table of its own: it changes no state, adds no evidence and never leads to an accusation. With
`[prioritize] accomplice_followups` it also asks for at most two more documents per person (`followups`).
"""

from collections import defaultdict

from chdb import session as chs

from auditclue.sql import quote, rows, table_exists

TABLE = "accomplices"


def spread(source: str, entries: set[str], messages: list[dict], preparers: dict[str, set[str]], proven: frozenset[str] = frozenset()) -> dict[str, dict]:
    """person -> {"from": who instructed them, "entries": {entry: what they did}}. messages: entry, sender, to, at, body."""
    by_entry: dict[str, list[dict]] = defaultdict(list)
    for m in messages:
        if m["entry"] in entries and m["sender"] and m["to"]:
            by_entry[m["entry"]].append(m)
    marked: dict[str, dict] = {}
    queue = [(source, set(entries))]
    while queue:
        sender, on = queue.pop(0)
        found: dict[str, dict[str, str]] = defaultdict(dict)
        for entry in sorted(on):
            told: dict[str, str] = {}  # receiver -> when the sender first wrote to them about this entry
            for m in by_entry[entry]:
                if m["sender"] == sender and m["to"] not in (sender, source):
                    told[m["to"]] = min(told.get(m["to"], m["at"]), m["at"])
            for person, at in sorted(told.items()):
                if person in marked or person in proven:
                    continue
                later = [m for m in by_entry[entry] if m["sender"] == person and m["at"] > at]
                if any(m["to"] == sender and "?" in m["body"] for m in later):
                    continue
                relayed = sorted({m["to"] for m in later if m["to"] not in (person, sender, source)})
                if person in preparers.get(entry, set()):
                    found[person][entry] = "prepared the entry"
                elif relayed:
                    found[person][entry] = f"passed it on to {', '.join(relayed)}"
        for person, done in sorted(found.items()):
            marked[person] = {"from": sender, "entries": done}
            queue.append((person, set(done)))
    return marked


def load(db: chs.Session) -> tuple[list[dict], dict[str, set[str]]]:
    """(messages, entry -> who prepared it) from the held documents and the ledger."""
    messages = rows(db, "SELECT entry_number AS entry, from_id AS sender, to_id AS to, sent_at AS at, body FROM doc_messages ORDER BY entry, at, row")
    preparers: dict[str, set[str]] = defaultdict(set)
    for r in rows(db, "SELECT entry_number AS e, person_id AS p FROM person_roles WHERE role = 'preparer' UNION DISTINCT "
                      "SELECT entry_number, person_id FROM doc_roles WHERE role = 'Prepared by' AND person_id != ''"):
        preparers[r["e"]].add(r["p"])
    return messages, preparers


def mark(db: chs.Session, findings: list[dict], names: dict[str, str]) -> list[dict]:
    """Write the `accomplices` table from the proven findings and return its rows."""
    cited: dict[str, set[str]] = defaultdict(set)
    for f in findings:
        if f["state"] in ("READY_FOR_REVIEW", "STRONG_CANDIDATE"):
            cited[f["person_id"]] |= set(f["transaction_ids"])
    db.query(f"DROP TABLE IF EXISTS {TABLE}")
    db.query(f"CREATE TABLE {TABLE} (person_id String, name String, source_id String, instructed_by String, entries Array(String), "
             "link Float64, note String) ENGINE = MergeTree ORDER BY (person_id, source_id)")
    if not cited:
        return []
    messages, preparers = load(db)
    held = {m["entry"] for m in messages}
    if not held:
        return []
    active: dict[str, set[str]] = defaultdict(set)
    for r in rows(db, "SELECT person_id AS p, entry_number AS e FROM person_roles WHERE role IN ('preparer', 'approver')"):
        active[r["p"]].add(r["e"])
    total = len(set().union(*active.values())) if active else 0
    out = []
    for source, entries in sorted(cited.items()):
        for person, m in sorted(spread(source, entries, messages, preparers, frozenset(cited)).items()):
            usual = len(active[person]) / total if total else 0.0
            here = len(active[person] & entries) / len(entries)
            link = round(here / usual, 1) if usual else 0.0
            did = "; ".join(f"{e}: {what}" for e, what in sorted(m["entries"].items())[:4])
            out.append({"person_id": person, "name": names.get(person, ""), "source_id": source, "instructed_by": m["from"], "entries": sorted(m["entries"]), "link": link,
                        "note": f"whom to ask first about {names.get(source, '')} ({source}): instructed in writing by {names.get(m['from'], '')} ({m['from']}), "
                                f"carried it out and asked nothing ({did}); ordinary staff do so too, this is no sign of guilt"})
    if out:
        db.query(f"INSERT INTO {TABLE} VALUES " + ", ".join(
            f"({quote(r['person_id'])}, {quote(r['name'])}, {quote(r['source_id'])}, {quote(r['instructed_by'])}, "
            f"[{', '.join(quote(e) for e in r['entries'])}], {r['link']!r}, {quote(r['note'])})" for r in out))
    return out


def followups(db: chs.Session, held: set[str], allowed: set[str] | None = None) -> list[dict]:
    """One more entry of the same proven lead for every marked person, while only one such entry is held: did they stay silent again?

    The entry is one the person prepared. Somebody who only relayed the instruction prepared nothing: then one prepared by the same
    clerk as the entry they relayed. The rest of the person's work is not touched."""
    if not table_exists(db, TABLE) or not table_exists(db, "findings"):
        return []
    marks = rows(db, f"SELECT person_id AS p, source_id AS s, entries AS es FROM {TABLE} ORDER BY p, s")
    if not marks:
        return []
    leads: dict[str, list[str]] = defaultdict(list)
    for r in rows(db, "SELECT DISTINCT person_id AS s, hypothesis_id AS h FROM findings WHERE state IN ('READY_FOR_REVIEW', 'STRONG_CANDIDATE') ORDER BY s, h"):
        leads[r["s"]].append(r["h"])
    inside: dict[str, dict[str, tuple[str, float]]] = defaultdict(dict)  # lead -> entry -> (ledger preparer, amount)
    wanted = sorted({h for m in marks for h in leads[m["s"]]})
    for r in rows(db, "SELECT he.hypothesis_id AS h, he.entry_number AS e, en.preparer_id AS who, toFloat64(en.amount) AS a FROM hypothesis_entries AS he "
                      "INNER JOIN entries AS en ON en.entry_number = he.entry_number WHERE he.hypothesis_id IN (" + (", ".join(quote(h) for h in wanted) or "''") + ")"):
        inside[r["h"]][r["e"]] = (r["who"], r["a"])
    out: list[dict] = []
    for m in marks:
        if any(o["person_id"] == m["p"] for o in out):
            continue
        for h in leads[m["s"]]:
            carried = [e for e in m["es"] if e in inside[h]]
            hands = {m["p"]} if any(inside[h][e][0] == m["p"] for e in carried) else {inside[h][e][0] for e in carried} - {""}
            same = {e: a for e, (who, a) in inside[h].items() if who in hands}
            fresh = [e for e in same if e not in held and (allowed is None or e in allowed)]
            if carried and fresh and len([e for e in same if e in held]) < 2:
                out.append({"entry_number": max(fresh, key=lambda e: (same[e], e)), "person_id": m["p"], "hyps": [h]})
                break
    return out
