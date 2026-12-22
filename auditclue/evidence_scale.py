"""Points of evidence: inside a level every further signal is worth less than the one before; levels do not affect each other.

    k-th signal of a level (k = 0, 1, ...) = base x (1 - DECAY)^(k(k+1)/2)        base 1 / 3 / 9 for levels 1 / 2 / 3
    level 2: 3, 2.49, 1.72, 0.98, 0.46, ...

The loss itself grows, so each level has a limit: 2.97 for level 1, 8.92 for level 2. However many signals of one level there
are, they stay below one signal of the next level. A constant loss has no useful limit (at 10% four level-2 signals outweigh
a level-3 one), and the hard caps used before made every lead above them equal. 17% is the mildest whole-percent loss with
this property. Measured in docs/experiments/stacking/RESULTS.md.
"""

BASE = {1: 1.0, 2: 3.0, 3: 9.0}
DECAY = 0.17


def level_points(level: int, n: int) -> float:
    """Points of `n` signals of one level (0 for an unknown level)."""
    return sum(BASE.get(level, 0.0) * (1 - DECAY) ** (k * (k + 1) / 2) for k in range(n))


def points(counts: dict[int, int]) -> float:
    """Points of a lead from the number of signals per level."""
    return round(sum(level_points(level, n) for level, n in counts.items()), 2)


def points_sql(counts: dict[int, str]) -> str:
    """The same for ClickHouse: `counts` maps a level to an SQL expression with the number of its signals."""
    return "round(" + " + ".join(
        f"{BASE[level]} * arraySum(k -> pow({1 - DECAY}, k * (k + 1) / 2), range(toUInt32({n})))" for level, n in sorted(counts.items())
    ) + ", 2)"
