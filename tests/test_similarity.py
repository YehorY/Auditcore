"""Similarity axis: numbers only, reliability measured on the learning company, never a finding, switchable off."""
import json

import numpy as np
import pytest

from auditclue import similarity as sim


def _company(n=200, seed=0):
    rng = np.random.default_rng(seed)
    return rng.random((n, 10))


def test_quantiles_are_scale_free_and_within_0_1():
    x = _company()
    assert np.allclose(sim.to_quantiles(x), sim.to_quantiles(x * 1000 + 5))
    q = sim.to_quantiles(x)
    assert q.min() >= 0 and q.max() <= 1


def test_quantiles_of_a_constant_column_are_one_half():
    assert np.allclose(sim.to_quantiles(np.ones((7, 2))), 0.5)


def test_siamese_is_deterministic_and_separates_the_examples():
    bg = _company() * 0.5 + 0.2
    ex = np.array([[0.98, 0.02] * 5, [0.97, 0.03] * 5])
    a = sim.Siamese(10, 1).fit(ex, bg, epochs=120)
    b = sim.Siamese(10, 1).fit(ex, bg, epochs=120)
    assert np.allclose(a.similarity(bg), b.similarity(bg))
    assert a.similarity(ex).min() > np.percentile(a.similarity(bg), 99)


def test_triplet_gradient_matches_finite_differences():
    net = sim.Siamese(4, 3)
    rng = np.random.default_rng(0)
    x = rng.random((5, 4))
    grad_out = rng.random((5, 8))
    gw, gb = net._backward(net.forward(x), grad_out)
    for i in range(3):
        for idx in [(0, 0), (1, 1)]:
            eps = 1e-6
            net.w[i][idx] += eps
            up = (net.embed(x) * grad_out).sum()
            net.w[i][idx] -= 2 * eps
            dn = (net.embed(x) * grad_out).sum()
            net.w[i][idx] += eps
            assert gw[i][idx] == pytest.approx((up - dn) / (2 * eps), rel=1e-3, abs=1e-6)


def test_class_with_one_example_is_not_reliable():
    r = sim.class_reliability(np.ones((1, 10)), _company())
    assert not r["reliable"] and "two" in r["why"]


def test_class_is_reliable_only_when_every_example_is_near_the_others():
    bg = _company() * 0.5 + 0.2
    near = np.array([[0.98, 0.02] * 5, [0.97, 0.03] * 5])
    far = np.array([[0.98, 0.02] * 5, [0.45, 0.45] * 5])
    assert sim.class_reliability(near, bg)["reliable"]
    assert not sim.class_reliability(far, bg)["reliable"]


def test_shipped_library_holds_numbers_only_and_one_reliable_class():
    text = sim.LIBRARY.read_text(encoding="utf-8")
    assert "p-0" not in text and "GJ-" not in text and "Anron" not in text
    classes = json.loads(text)["classes"]
    assert [c["id"] for c in classes] == ["ghost_payroll"]
    assert classes[0]["reliability"]["reliable"] and len(classes[0]["examples"]) == 2
    assert all(0 <= v <= 1 for row in classes[0]["background"] for v in row)


def test_switched_off_or_unreliable_class_has_no_effect(tmp_path):
    assert sim.accepted_similar(None, {}) == {}
    assert sim.accepted_similar(None, {"similarity": {"enabled": False}}) == {}
    bad = {"id": "x", "entity": "payee", "examples": [[0.5] * 10], "background": [[0.1] * 10], "reliability": {"reliable": False}}
    assert sim.score_classes(None, [bad]) == []


def test_missing_library_is_empty(tmp_path):
    assert sim.load_library(tmp_path / "none.json") == []


class _Db:
    """Stands in for the database in `exhausted_classes`."""


def _repeats(monkeypatch, actors, order):
    members = [{"hypothesis_id": f"person:p{i}", "entry_number": f"E{i}"} for i in range(len(order))]
    roles = [{"entry_number": e, "person_id": a} for e, a in actors.items() if a]
    monkeypatch.setattr(sim, "table_exists", lambda db, t: True)
    monkeypatch.setattr(sim, "rows", lambda db, sql: members if "hypothesis_entries" in sql else roles)
    similar = {f"person:p{i}": {"class_id": "g", "similarity": 1.0} for i in range(len(order))}
    return sim.class_repeats(_Db(), similar, order)


def test_repeats_count_documents_that_name_nobody_new(monkeypatch):
    actors = {"E0": "a", "E1": "b", "E2": "a", "E3": "a", "E4": "b"}
    assert _repeats(monkeypatch, actors, list(actors)) == {"g": 3}


def test_a_new_person_resets_the_repeats(monkeypatch):
    actors = {"E0": "a", "E1": "a", "E2": "a", "E3": "c"}
    assert _repeats(monkeypatch, actors, list(actors)) == {"g": 0}


def test_a_document_that_names_nobody_is_not_a_repeat(monkeypatch):
    assert _repeats(monkeypatch, {"E0": "a", "E1": "", "E2": ""}, ["E0", "E1", "E2"]) == {"g": 0}


def test_multiplier_is_soft_and_has_a_floor():
    p = {"similarity": {"repeats_to_floor": 4}}
    m = [sim.repeat_multiplier(r, p, 0.35) for r in (0, 2, 4, 9)]
    assert m[0] == 1.0 and m[1] == pytest.approx(0.675) and m[2] == m[3] == pytest.approx(0.35)
    assert sim.repeat_multiplier(9, {"similarity": {"repeats_to_floor": 0}}, 0.35) == 1.0


def test_weight_share_is_capped():
    assert sim.similarity_weight(8.5, {"similarity": {"weight_share": 0.15}}) / (8.5 + sim.similarity_weight(8.5, {"similarity": {"weight_share": 0.15}})) == pytest.approx(0.15)
    assert sim.similarity_weight(8.5, {"similarity": {"weight_share": 0.9}}) == sim.similarity_weight(8.5, {"similarity": {"weight_share": 0.15}})


def _hyp(i, points, l2=1):
    return {"hypothesis_id": f"person:p{i}", "points": points, "exposure": 1000.0 * (i + 1), "linked": 0, "sources": 1, "rules": 1,
            "flags": i + 1, "declared": 0, "l2_rules": l2, "l3_rules": 0, "schemes": ["s"]}


def test_axis_raises_a_similar_lead_and_changes_nothing_without_one():
    from auditclue.s4_prioritize import _score_hypotheses
    hyps = [_hyp(i, 3) for i in range(30)]
    tiers = {h["hypothesis_id"]: "grey" for h in hyps}
    rel = {h["hypothesis_id"]: 1.0 for h in hyps}
    params = {"method": "hybrid_topsis_wpm", "similarity": {"weight_share": 0.10}}
    base, _, _ = _score_hypotheses(hyps, tiers, rel, params)
    none, _, _ = _score_hypotheses(hyps, tiers, rel, params, similar={})
    assert base == none
    up, result, bounds = _score_hypotheses(hyps, tiers, rel, params, similar={"person:p3": {"class_id": "g", "similarity": 1.0}})
    rank = lambda s: sorted(s, key=lambda h: -s[h]).index("person:p3")
    assert rank(up) < rank(base) and "similarity" in result.used and len(bounds[0]) == 5
    assert max(up.values()) <= 1.0 and min(up.values()) >= 0.0
    again, _, _ = _score_hypotheses(hyps, tiers, rel, params, bounds=bounds, similar={"person:p3": {"class_id": "g", "similarity": 1.0}})
    assert again == up
    _score_hypotheses(hyps, tiers, rel, params, bounds=bounds)  # frozen with the axis, none left: must not fail
    _score_hypotheses(hyps, tiers, rel, params, bounds=(bounds[0][:4], bounds[1][:4]), similar={"person:p3": {"class_id": "g", "similarity": 1.0}})


def test_single_ranking_puts_every_label_on_one_scale():
    from auditclue.s4_prioritize import _score_hypotheses
    hyps = [_hyp(i, 3) for i in range(20)] + [{**_hyp(20, 12), "l3_rules": 1}, {**_hyp(21, 1), "l2_rules": 0}]
    tiers = {h["hypothesis_id"]: "grey" for h in hyps}
    tiers["person:p20"], tiers["person:p21"], tiers["person:p0"] = "obvious", "noise", "excluded"
    rel = {h["hypothesis_id"]: 1.0 for h in hyps}
    params = {"method": "hybrid_topsis_wpm", "single_ranking": True}
    s, result, bounds = _score_hypotheses(hyps, tiers, rel, params)
    assert result.used == ["points", "exposure", "density"] or set(result.used) <= {"points", "exposure", "linked", "density"}
    assert bounds[0][0] == 3.0 and s["person:p0"] == 0.0
    assert 0.0 <= s["person:p21"] < s["person:p20"] <= 1.0
    old, _, _ = _score_hypotheses(hyps, tiers, rel, {"method": "hybrid_topsis_wpm", "single_ranking": False})
    assert old["person:p20"] >= 0.8  # the previous behaviour is unchanged without the switch
