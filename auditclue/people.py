"""An order in which to look at the people on the leads (docs/experiments/two_roles, part 2). It decides nothing: states come from the gate only.

Everybody on a lead is ranked twice, by criteria that belong to one role each:

    organiser  gains from whoever is paid; asked for the entry first, or a document names them as its initiator; broke a control; met a
               target of their own
    helper     acted on a written instruction; asked nothing back; the instruction came from somebody with a sign of an organiser;
               carried the entry out without approving it

Ordinary staff tend to hold similar places in both tables, people with a clear part in a scheme distant ones, whichever part it is. The
distance between the two places is one criterion of a final TOPSIS table, next to four that fit everybody: document evidence about
the person, the money and the share of the lead they are tied to, and the strength of the lead.
"""

from collections import defaultdict

import numpy as np
from chdb import session as chs

from auditclue.evidence_scale import points
from auditclue.patterns import KEY
from auditclue.result_route import targets_met
from auditclue.sql import quote, rows
from auditclue.topsis import fit_reference_bounds, hybrid_topsis_wpm

TABLE = "people"
ORGANISER = ("benefit", "initiated", "control", "target")
HELPER = ("on_instruction", "silent", "for_organiser", "executed_only")
COMMON = ("evidence", "money", "presence", "lead_points")


def _acts(db: chs.Session, control_roles: set[str], initiating_roles: set[str]) -> dict[str, dict]:
    """entry with documents -> who did what on it"""
    entry = {r["e"]: r for r in rows(db, "SELECT entry_number AS e, toString(posting_date) AS d, toFloat64(amount) AS a FROM entries WHERE entry_number IN "
                                         "(SELECT arrayJoin(arrayConcat([entry_number], request_entries)) FROM documents)")}
    who: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))  # kind of act -> entry -> people
    for r in rows(db, "SELECT entry_number AS e, person_id AS p, toString(role) AS r FROM person_roles WHERE role IN ('preparer', 'approver')"):
        who[r["r"]][r["e"]].add(r["p"])
    limit = {r["p"]: r["l"] for r in rows(db, "SELECT person_id AS p, toFloat64OrNull(approval_limit) AS l FROM persons") if r["l"] is not None}
    for e, x in entry.items():  # approved against their own limit, or prepared and approved alone
        who["control"][e] |= {p for p in who["approver"][e] if p in who["preparer"][e] or x["a"] > limit.get(p, float("inf"))}
    for r in rows(db, "SELECT DISTINCT entry_number AS e, person_id AS p, role FROM doc_roles WHERE person_id != ''"):
        kinds = [k for k, yes in (("named", r["role"] in initiating_roles), ("control", r["role"] in control_roles),
                                  ("preparer", r["role"] == "Prepared by"), ("approver", r["role"] == "Approved by")) if yes]
        for k in kinds:
            who[k][r["e"]].add(r["p"])
    messages = defaultdict(list)
    for m in rows(db, "SELECT entry_number AS e, from_id AS a, to_id AS b, sent_at AS at, body FROM doc_messages "
                      "WHERE from_id != '' AND to_id != '' AND from_id != to_id ORDER BY e, at, row"):
        messages[m["e"]].append(m)
    staff = {r["n"]: r["k"] for r in rows(db, f"SELECT employee_no AS n, {KEY('name')} AS k FROM persons WHERE employee_no != ''")}
    paid = defaultdict(set)
    for r in rows(db, "SELECT entry_number AS e, subject_key AS k, employee_no AS n FROM entry_parties"):
        paid[r["e"]] |= {x for x in (r["k"], staff.get(r["n"], "")) if x}
    out = {}
    for e, x in entry.items():
        before = [m for m in messages[e] if m["at"][:10] <= x["d"]]
        told: dict[str, tuple[str, set[str]]] = {}  # receiver -> (when first, everybody who wrote to them before posting)
        for m in before:
            told.setdefault(m["b"], (m["at"], set()))[1].add(m["a"])
        passed = {m["a"] for m in before if m["a"] in told and m["at"] > told[m["a"]][0]
                  and m["b"] not in {y["a"] for y in before if y["b"] == m["a"] and y["at"] < m["at"]}}
        did = who["preparer"][e] | who["approver"][e] | passed
        first = before[0]["a"] if before else ""
        asked_for_it = {first} if first and first not in told and any(m["a"] == first and m["b"] in did for m in before) else set()
        out[e] = {"amount": x["a"], "paid": paid[e], "initiated": asked_for_it | who["named"][e], "control": who["control"][e],
                  "instructed": {p: senders for p, (_, senders) in told.items() if p in did}, "asked": {m["a"] for m in messages[e] if "?" in m["body"]},
                  "executed_only": (who["preparer"][e] | passed) - who["approver"][e], "on": did | who["named"][e] | who["control"][e] | ({first} - {""}),
                  "tied": did | who["named"][e] | who["control"][e] | {m["a"] for m in before}}
    return out


def _criteria(db: chs.Session, acts: dict[str, dict]) -> list[dict]:
    """One row per (lead, person): every criterion of the three tables."""
    leads = defaultdict(set)
    for r in rows(db, "SELECT hypothesis_id AS h, entry_number AS e FROM hypothesis_entries"):
        if r["e"] in acts:
            leads[r["h"]].add(r["e"])
    strength = {r["h"]: float(r["p"]) for r in rows(db, "SELECT hypothesis_id AS h, points AS p FROM hypotheses")}
    links = defaultdict(set)
    for r in rows(db, "SELECT person_id AS p, subject_key AS k FROM interest_links"):
        links[r["p"]].add(r["k"])
    facts, cleared = defaultdict(lambda: defaultdict(set)), set()
    for r in rows(db, "SELECT hypothesis_id AS h, person_id AS p, toString(kind) AS k, toString(source) AS s, level AS l, field AS f FROM evidence WHERE person_id != ''"):
        if r["k"] == "counter":
            cleared.add((r["h"], r["p"]))
        elif r["k"] == "supporting" and r["s"] == "document" and r["l"]:
            facts[(r["h"], r["p"])][r["l"]].add(r["f"])  # one signal per kind of fact, however many entries show it
    targets = set(targets_met(db))
    out = []
    for h, entries in sorted(leads.items()):
        on = [acts[e] for e in sorted(entries)]
        paid = set().union(*(x["paid"] for x in on))
        gains = {p for p, keys in links.items() if keys & paid}
        people = gains.union(*(x["on"] for x in on))
        share = lambda f: sum(map(f, on)) / len(on)  # noqa: B023,E731
        organisers = {p for p in people if p in gains or p in targets or any(p in x["initiated"] or p in x["control"] for x in on)}
        for p in sorted(people):
            level = {lv: len(f) for lv, f in facts[(h, p)].items()}
            out.append({
                "lead": h, "person": p, "benefit": float(p in gains), "target": float(p in targets),
                "initiated": share(lambda x: p in x["initiated"]), "control": share(lambda x: p in x["control"]),
                "on_instruction": share(lambda x: p in x["instructed"]), "silent": share(lambda x: p in x["instructed"] and p not in x["asked"]),
                "for_organiser": share(lambda x: bool(x["instructed"].get(p, set()) & organisers - {p})), "executed_only": share(lambda x: p in x["executed_only"]),
                "evidence": 0.0 if (h, p) in cleared else points(level), "money": float(np.log1p(sum(x["amount"] for x in on if p in x["tied"]))),
                "presence": share(lambda x: p in x["tied"]), "lead_points": strength.get(h, 0.0)})
    return out


def _table(criteria: list[dict], names: tuple[str, ...], fixed: bool) -> np.ndarray:
    m = np.array([[x[n] for n in names] for x in criteria], dtype=float)
    if fixed:  # the criteria of a role are shares: the same 0..1 scale in every case; two extra rows keep each of them in play
        m = np.vstack([m, np.zeros(len(names)), np.ones(len(names))])
        bounds = (np.zeros(len(names)), np.ones(len(names)))
    else:
        bounds = fit_reference_bounds(m, list(names), domain_bounds={"clarity": (0.0, 1.0)})
    equal = {n: 1.0 for n in names}
    return hybrid_topsis_wpm(m, list(names), equal, {n: True for n in names}, m.sum(axis=1), bounds=bounds).scores[: len(criteria)]


def _best(criteria: list[dict], scores: np.ndarray) -> dict[str, tuple[float, str]]:
    """person -> (highest score, the lead it is on)"""
    best: dict[str, tuple[float, str]] = {}
    for x, s in zip(criteria, scores):
        if x["person"] not in best or s > best[x["person"]][0]:
            best[x["person"]] = (float(s), x["lead"])
    return best


def _places(best: dict[str, tuple[float, str]]) -> dict[str, float]:
    s = np.array([v for v, _ in best.values()])
    return {p: float((s > v).sum() + ((s == v).sum() + 1) / 2) for p, (v, _) in best.items()}


def order(criteria: list[dict]) -> list[dict]:
    """Everybody once, the first to look at on top."""
    if not criteria:
        return []
    organiser, helper = _places(_best(criteria, _table(criteria, ORGANISER, True))), _places(_best(criteria, _table(criteria, HELPER, True)))
    clarity = {p: abs(organiser[p] - helper[p]) / max(1, len(organiser) - 1) for p in organiser}
    final = _best(criteria, _table([{**x, "clarity": clarity[x["person"]]} for x in criteria], (*COMMON, "clarity"), False))
    signs = defaultdict(set)
    for x in criteria:
        signs[x["person"]] |= {k for k in (*ORGANISER, *HELPER) if x[k] > 0}
    out = []
    for i, (p, (score, lead)) in enumerate(sorted(final.items(), key=lambda kv: (-kv[1][0], kv[0])), 1):
        role = "organiser" if organiser[p] < helper[p] and signs[p] & set(ORGANISER) else "helper" if helper[p] < organiser[p] and signs[p] & set(HELPER) else ""
        out.append({"place": i, "person_id": p, "score": round(score, 4), "closer_to": role, "clarity": round(clarity[p], 3), "organiser_place": organiser[p],
                    "helper_place": helper[p], "lead": lead, "signs": [k for k in (*ORGANISER, *HELPER) if k in signs[p]]})
    return out


def rank(db: chs.Session, control_roles: set[str], initiating_roles: set[str], names: dict[str, str]) -> list[dict]:
    """Write the table `people` and return it. Needs the evidence of S7."""
    found = [{**x, "name": names.get(x["person_id"], "")} for x in order(_criteria(db, _acts(db, control_roles, initiating_roles)))]
    db.query(f"DROP TABLE IF EXISTS {TABLE}")
    db.query(f"CREATE TABLE {TABLE} (place UInt32, person_id String, name String, score Float64, closer_to LowCardinality(String), clarity Float64, "
             "organiser_place Float64, helper_place Float64, lead String, signs Array(String)) ENGINE = MergeTree ORDER BY place")
    if found:
        db.query(f"INSERT INTO {TABLE} VALUES " + ", ".join(
            f"({x['place']}, {quote(x['person_id'])}, {quote(x['name'])}, {x['score']!r}, {quote(x['closer_to'])}, {x['clarity']!r}, {x['organiser_place']!r}, "
            f"{x['helper_place']!r}, {quote(x['lead'])}, [{', '.join(map(quote, x['signs']))}])" for x in found))
    return found
