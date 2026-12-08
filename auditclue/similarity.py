"""Similarity to known schemes: a free prior for S4, never a reason to accuse.

A small Siamese network (numpy, no extra dependency) compares the behaviour of an entity with the examples of a scheme that
was confirmed on another company. The rule it feeds is:

    similar to a known scheme AND the class is reliable   -> a value on the `similarity` axis of the MCDA ranking (S4), with a
                                                             small capped weight: it only moves the order of document requests
    similar, but the class is not reliable                -> no axis: honest look-alikes share the behaviour
    not similar                                           -> 0 on the axis: the other criteria decide

There is no tier, gate or stop. Once documents of a class name nobody new, its reliability multiplier falls (outside the MCDA),
so the class sinks in the queue by itself.

Similarity says which scheme, not who did it. The person is named by a document, and only S7 can make a finding.

The library (`config/known_schemes.json`) holds numbers only, no names or ids: for each class the examples and the other
entities of the company it was learned on, as within-company quantiles. A class is reliable when every example, left out in
turn, ranks in the top `RELIABLE_SHARE` of that company by similarity to the remaining examples; with fewer than two examples
it cannot be measured, so it is not reliable. Nothing of the company under investigation enters the library, the threshold or
the reliability.

    python -m auditclue.similarity build practice ghost_payroll p-00001 p-00002
"""

import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from chdb import session as chs

from auditclue.config import REPO_ROOT
from auditclue.sql import quote, rows, table_exists

LIBRARY = REPO_ROOT / "config" / "known_schemes.json"
RELIABLE_SHARE = 0.01
PAYEE_FEATURES = ("n", "first_month", "last_month", "gaps", "cv", "log_net", "ratio_to_title", "role_activity", "claims", "interval_cv")
SEEDS = 8
WEIGHT_CAP = 0.15  # the axis never gets more than this share of the total weight
EPOCHS = 250


# ------------------------------------------------------------------------------------------------- descriptors
def _cv(values: list[float]) -> float:
    mean = statistics.mean(values) if values else 0.0
    return statistics.pstdev(values) / mean if len(values) > 1 and mean else 0.0


def payee_descriptors(db: chs.Session, *, cash_account_like: str = "%CASH%") -> dict[str, list[float]]:
    """person_id -> behaviour of that payroll payee, from the ledger and the staff list only. At least two payslips."""
    if not table_exists(db, "person_roles") or not table_exists(db, "entry_parties") or not table_exists(db, "ledger_lines"):
        return {}
    staff = {r["n"]: r for r in rows(db, "SELECT employee_no AS n, person_id AS p, title AS t FROM persons")}
    activity = {r["p"]: r["c"] for r in rows(
        db, "SELECT person_id AS p, count() AS c FROM person_roles WHERE role IN ('preparer', 'approver') GROUP BY p")}
    claims = {r["n"]: r["c"] for r in rows(
        db, "SELECT employee_no AS n, count() AS c FROM entry_parties WHERE pattern_id = 'expense_claim' AND employee_no != '' GROUP BY n")}
    pay: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for r in rows(
        db,
        "SELECT ep.employee_no AS n, l.entry_number AS e, toString(any(l.posting_date)) AS d, "
        f"sum(if(l.account LIKE {quote(cash_account_like)}, toFloat64(l.credit), 0)) AS net FROM ledger_lines AS l "
        "INNER JOIN entry_parties AS ep ON ep.entry_number = l.entry_number "
        "WHERE l.source = 'Payroll' AND ep.employee_no != '' GROUP BY n, e ORDER BY n, d, e",
    ):
        pay[r["n"]].append((r["d"], r["net"]))
    by_title: dict[str, list[float]] = defaultdict(list)
    for n, slips in pay.items():
        if n in staff:
            by_title[staff[n]["t"]].append(statistics.median(v for _, v in slips))
    title_median = {t: statistics.median(v) for t, v in by_title.items()}
    years = [int(d[:4]) for slips in pay.values() for d, _ in slips]
    year0 = min(years) if years else 0
    out = {}
    for n, slips in sorted(pay.items()):
        values = [v for _, v in slips if v > 0]
        if n not in staff or len(values) < 2:
            continue
        months = [12 * (int(d[:4]) - year0) + int(d[5:7]) for d, _ in slips]
        person = staff[n]["p"]
        base = title_median.get(staff[n]["t"], 0.0)
        med = statistics.median(values)
        out[person] = [
            float(len(values)), float(min(months)), float(max(months)), float(max(months) - min(months) + 1 - len(values)), _cv(values),
            math.log(med), math.log(med / base) if base > 0 else 0.0, math.log1p(activity.get(person, 0)), math.log1p(claims.get(n, 0)),
            _cv([float(b - a) for a, b in zip(months, months[1:])] or [0.0]),
        ]
    return out


DESCRIPTORS = {"payee": payee_descriptors}


def to_quantiles(x: np.ndarray) -> np.ndarray:
    """Each column as its mid-rank share within this company: scale-free, so two companies are comparable."""
    q = np.zeros_like(x, dtype=float)
    for j in range(x.shape[1]):
        s = np.sort(x[:, j])
        q[:, j] = (np.searchsorted(s, x[:, j], "left") + np.searchsorted(s, x[:, j], "right")) / 2 / len(s)
    return q


# ------------------------------------------------------------------------------------------------- Siamese network
class Siamese:
    """Shared MLP d -> 32 -> 16 -> 8, triplet loss, Adam. Positive pairs are noisy copies ("mutations") of the same examples."""

    def __init__(self, dim: int, seed: int):
        self.rng = np.random.default_rng(seed)
        sizes = (dim, 32, 16, 8)
        self.w = [self.rng.normal(0, math.sqrt(2 / a), (a, b)) for a, b in zip(sizes, sizes[1:])]
        self.b = [np.zeros(b) for b in sizes[1:]]
        self.m = [np.zeros_like(p) for p in self.w + self.b]
        self.v = [np.zeros_like(p) for p in self.w + self.b]
        self.t = 0

    def forward(self, x: np.ndarray) -> list[np.ndarray]:
        acts = [x]
        for i, (w, b) in enumerate(zip(self.w, self.b)):
            z = acts[-1] @ w + b
            acts.append(np.maximum(z, 0) if i < len(self.w) - 1 else z)
        return acts

    def embed(self, x: np.ndarray) -> np.ndarray:
        return self.forward(x)[-1]

    def _backward(self, acts: list[np.ndarray], grad: np.ndarray) -> tuple[list[np.ndarray], list[np.ndarray]]:
        gw, gb = [None] * len(self.w), [None] * len(self.w)
        for i in reversed(range(len(self.w))):
            gw[i] = acts[i].T @ grad
            gb[i] = grad.sum(axis=0)
            grad = (grad @ self.w[i].T) * (acts[i] > 0 if i else 1)
        return gw, gb

    def _mutate(self, x: np.ndarray, n: int) -> np.ndarray:
        y = np.repeat(x[None], n, axis=0) + self.rng.normal(0, 0.06, (n, x.size))
        mask = self.rng.random((n, x.size)) < 0.1
        y[mask] = self.rng.random(int(mask.sum()))
        return np.clip(y, 0, 1)

    def fit(self, examples: np.ndarray, others: np.ndarray, epochs: int = EPOCHS, batch: int = 32, lr: float = 1e-2, margin: float = 1.0) -> "Siamese":
        for _ in range(epochs):
            ref = examples[self.rng.integers(len(examples))]
            a, p = self._mutate(ref, batch), self._mutate(ref, batch)
            n = others[self.rng.integers(len(others), size=batch)]
            acts_a, acts_p, acts_n = self.forward(a), self.forward(p), self.forward(n)
            dp, dn = acts_a[-1] - acts_p[-1], acts_a[-1] - acts_n[-1]
            lp, ln = np.sqrt((dp**2).sum(1) + 1e-12), np.sqrt((dn**2).sum(1) + 1e-12)
            active = ((lp - ln + margin) > 0)[:, None] / batch
            gp, gn = dp / lp[:, None] * active, dn / ln[:, None] * active
            grads = [self._backward(acts_a, gp - gn), self._backward(acts_p, -gp), self._backward(acts_n, gn)]
            flat = [sum(g[k][i] for g in grads) + (1e-4 * self.w[i] if k == 0 else 0) for k in (0, 1) for i in range(len(self.w))]
            self.t += 1
            for j, (param, g) in enumerate(zip(self.w + self.b, flat)):
                self.m[j] = 0.9 * self.m[j] + 0.1 * g
                self.v[j] = 0.999 * self.v[j] + 0.001 * g * g
                param -= lr * (self.m[j] / (1 - 0.9**self.t)) / (np.sqrt(self.v[j] / (1 - 0.999**self.t)) + 1e-8)
        self.examples_emb = self.embed(examples)
        return self

    def similarity(self, x: np.ndarray) -> np.ndarray:
        e = self.embed(x)
        return -np.sqrt(((e[:, None] - self.examples_emb[None]) ** 2).sum(2)).min(axis=1)


def class_reliability(examples: np.ndarray, background: np.ndarray) -> dict:
    """Leave one example out, rank it among all other entities of the learning company by distance to the remaining examples."""
    if len(examples) < 2:
        return {"leave_one_out": [], "of": len(background) + len(examples), "reliable": False, "why": "fewer than two known examples"}
    pool = np.vstack([examples, background])
    ranks = []
    for k in range(len(examples)):
        refs = np.delete(examples, k, axis=0)
        dist = np.sqrt(((pool[:, None] - refs[None]) ** 2).sum(2)).min(axis=1)
        others = [i for i in range(len(pool)) if i != k and i >= len(examples)]  # the other examples are not competitors
        ranks.append(1 + sum(bool(dist[i] < dist[k]) for i in others))
    limit = RELIABLE_SHARE * len(pool) + 1
    ok = max(ranks) <= limit
    return {"leave_one_out": ranks, "of": len(pool), "reliable": ok, "why": f"worst rank {max(ranks)} of {len(pool)}, limit {limit:.1f}"}


# ------------------------------------------------------------------------------------------------- library
def build_class(db: chs.Session, class_id: str, entity: str, example_ids: list[str]) -> dict:
    """One library class, learned on the company in `db`. `example_ids` are people confirmed to belong to the scheme."""
    described = DESCRIPTORS[entity](db)
    missing = [e for e in example_ids if e not in described]
    if missing:
        raise ValueError(f"no descriptor for {missing}")
    ids = sorted(described)
    q = to_quantiles(np.array([described[i] for i in ids], float)).round(4)
    examples = q[[ids.index(e) for e in example_ids]]
    background = q[[i for i, x in enumerate(ids) if x not in set(example_ids)]]
    return {"id": class_id, "entity": entity, "features": list(PAYEE_FEATURES), "examples": examples.tolist(),
            "background": background.tolist(), "reliability": class_reliability(examples, background)}


def load_library(path: Path = LIBRARY) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["classes"] if path.is_file() else []


def score_classes(db: chs.Session, library: list[dict]) -> list[dict]:
    """Every entity of the current company against every reliable class. `accepted`: at least half of the networks place it above
    their own threshold, which is the highest similarity any non-example entity reached on the learning company."""
    out = []
    for cls in library:
        if not cls["reliability"]["reliable"]:
            continue
        described = DESCRIPTORS[cls["entity"]](db)
        ids = sorted(described)
        if len(ids) < 20:
            continue
        x = to_quantiles(np.array([described[i] for i in ids], float))
        examples, background = np.array(cls["examples"]), np.array(cls["background"])
        votes, ranks = np.zeros(len(ids)), np.zeros(len(ids))
        for seed in range(SEEDS):
            net = Siamese(x.shape[1], seed).fit(examples, background)
            sim = net.similarity(x)
            votes += sim > net.similarity(background).max()
            ranks += np.argsort(np.argsort(sim)) / len(ids)
        for i, entity_id in enumerate(ids):
            out.append({"class_id": cls["id"], "person_id": entity_id, "similarity": round(float(ranks[i] / SEEDS), 6),
                        "accepted": bool(votes[i] / SEEDS >= 0.5)})
    return out


def accepted_similar(db: chs.Session, params: dict) -> dict[str, dict]:
    """hypothesis id ("person:<id>") -> {class_id, similarity} for accepted entities. Empty when switched off."""
    settings = params.get("similarity", {})
    if not settings.get("enabled", False):
        return {}
    path = Path(settings["library"]) if settings.get("library") else LIBRARY
    if not path.is_absolute():
        path = REPO_ROOT / path
    found = {}
    for r in score_classes(db, load_library(path)):
        if r["accepted"]:
            found[f"person:{r['person_id']}"] = {"class_id": r["class_id"], "similarity": r["similarity"]}
    return found


def similarity_weight(other_weights: float, params: dict) -> float:
    """Weight of the axis from the configured share of the total (default 10%), never above WEIGHT_CAP."""
    share = min(WEIGHT_CAP, max(0.0, float(params.get("similarity", {}).get("weight_share", 0.10))))
    return share / (1.0 - share) * other_weights


def class_repeats(db: chs.Session, similar: dict[str, dict], held_order: list[str]) -> dict[str, int]:
    """Per class: how many of the latest held documents of similar entities in a row named nobody new.

    Who set the payee up is the 'Changed by' / 'Account entered on that payment by' role of the entry's documents (S6).
    A document that names nobody is not a repeat."""
    if not similar or not held_order or not table_exists(db, "doc_roles"):
        return {}
    members = rows(db, "SELECT hypothesis_id, entry_number FROM hypothesis_entries WHERE hypothesis_id IN ("
                   + ", ".join(quote(h) for h in sorted(similar)) + ")")
    class_of = {m["entry_number"]: similar[m["hypothesis_id"]]["class_id"] for m in members}
    actor_of: dict[str, set[str]] = defaultdict(set)
    for r in rows(db, "SELECT entry_number, person_id FROM doc_roles WHERE person_id != '' AND role IN "
                      "('Changed by', 'Account entered on that payment by')"):
        actor_of[r["entry_number"]].add(r["person_id"])
    out: dict[str, int] = {}
    for cls in sorted({c["class_id"] for c in similar.values()}):
        seen: set[str] = set()
        repeat = 0
        for entry in (e for e in held_order if class_of.get(e) == cls):
            actors = actor_of.get(entry, set())
            if not actors:
                continue
            repeat = repeat + 1 if actors <= seen else 0
            seen |= actors
        out[cls] = repeat
    return out


def repeat_multiplier(repeats: int, params: dict, r_min: float) -> float:
    """1 while documents still name new people, falling linearly to `r_min` after `repeats_to_floor` repeats. Soft, never a stop."""
    floor_at = int(params.get("similarity", {}).get("repeats_to_floor", 4))
    if floor_at <= 0:
        return 1.0
    return 1.0 - (1.0 - r_min) * min(1.0, repeats / floor_at)


def main(argv: list[str]) -> int:
    if len(argv) < 4 or argv[0] != "build":
        print(__doc__.strip().splitlines()[-1].strip())
        return 2
    from auditclue.ingest import open_db

    _, dataset, class_id, *examples = argv
    db = open_db(dataset)
    try:
        cls = build_class(db, class_id, "payee", examples)
    finally:
        db.close()
    classes = [c for c in load_library() if c["id"] != class_id] + [cls]
    LIBRARY.write_text(json.dumps({"classes": classes}, separators=(",", ":")), encoding="utf-8")
    print(f"{class_id}: {len(cls['examples'])} examples, {len(cls['background'])} others, reliability {cls['reliability']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
