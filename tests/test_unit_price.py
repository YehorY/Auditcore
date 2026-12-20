"""The dynamic stop threshold: a price per unit taken from the case itself."""

import pytest

from auditclue.s4_prioritize import unit_price

SCORE, FULL = {"a": 0.4, "b": 0.1}, {"a": 1.0, "b": 0.5}  # b was damped: 0.2 at reliability 1


def test_free_while_nothing_is_read_or_everything_confirms():
    assert unit_price(0, 100, [], set(), {}, {}) == 0
    assert unit_price(50, 100, ["a", "b"], {"a", "b"}, SCORE, FULL) == 0


def test_rises_with_spending_and_with_dry_documents():
    assert unit_price(50, 100, ["a", "b"], {"a"}, SCORE, FULL) == pytest.approx(0.5 * 0.5 * 0.3)
    assert unit_price(50, 100, ["a", "b"], set(), SCORE, FULL) == pytest.approx(0.5 * 0.3)
    assert unit_price(100, 100, ["a", "b"], set(), SCORE, FULL) == pytest.approx(0.3)


def test_never_above_the_average_lead_and_safe_without_a_budget():
    assert unit_price(500, 100, ["a", "b"], set(), SCORE, FULL) == pytest.approx(0.3)
    assert unit_price(5, 0, ["a", "b"], set(), SCORE, FULL) == 0
