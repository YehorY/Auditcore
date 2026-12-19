"""The evidence scale: diminishing inside a level, never above one signal of the next level."""

import pytest

from auditclue.evidence_scale import BASE, level_points, points, points_sql


def test_first_signals():
    assert [round(level_points(2, n), 2) for n in range(5)] == [0, 3, 5.49, 7.21, 8.19]
    assert points({1: 1, 2: 1}) == 4 and points({3: 1}) == 9 and points({}) == 0


@pytest.mark.parametrize("level", [1, 2])
def test_any_number_of_signals_stays_below_one_of_the_next_level(level):
    assert level_points(level, 1000) < BASE[level + 1]


def test_every_further_signal_adds_less_but_something():
    gains = [level_points(2, n + 1) - level_points(2, n) for n in range(8)]
    assert all(a > b > 0 for a, b in zip(gains, gains[1:]))


def test_level_zero_adds_nothing():
    assert points({0: 7, 2: 1}) == 3


def test_sql_matches_python(tmp_path):
    from chdb import session as chs

    db = chs.Session(str(tmp_path / "db"))
    try:
        for a, b, c in ((0, 0, 0), (1, 0, 0), (2, 3, 0), (4, 5, 2), (30, 30, 30)):
            got = float(db.query(f"SELECT {points_sql({1: str(a), 2: str(b), 3: str(c)})}", "CSV").data())
            assert got == pytest.approx(points({1: a, 2: b, 3: c}), abs=0.011)
    finally:
        db.close()
