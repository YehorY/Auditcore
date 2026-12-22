# Diminishing returns inside an evidence level (2026-12-19)

Protocol: `PROTOCOL.md`. Script: `run_stacking.py`. Code unchanged, variants patched in memory. 315 plans on the Final, 91 loops, 0 failed.
Mean culprits reached over a 177-unit plan; in brackets, paired seeds better / worse than the caps (of 10).

| Decay per repeat | clean | +50% false subjects | +100% false subjects |
|---|---|---|---|
| **caps (now)** | **7.80** | **6.60** | **4.99** |
| different rules, 5% | 7.79 | 6.60 (5/4) | 5.00 (7/2) |
| different rules, 10% | 7.80 | 6.59 (5/4) | 5.00 (8/2) |
| different rules, 15% | 7.79 | 6.55 (4/6) | 4.96 (4/6) |
| different rules, 20% | 7.69 | 6.52 (2/8) | 4.93 (2/8) |
| different rules, 25 / 30 / 40% | 7.60 / 7.56 / 7.55 | 6.47 / 6.45 / 6.47 | 4.92 / 4.93 / 4.97 |
| every firing, 5 / 10 / 15% | 6.55 / 7.12 / 7.36 | 5.58 / 5.52 / 5.48 | 5.07 / 5.15 / 5.13 |
| every firing, 20 / 25 / 30 / 40% | 7.53 / 7.57 / 7.48 / 7.45 | 5.45 / 5.55 / 5.89 / 6.33 | 5.04 / 4.92 / 4.80 / 4.86 |

Practice (5 of 6, 0 wrong, 130 units in every variant): caps find at 5/15/30/35/55; different rules 10% and 20% at 5/10/25/30/55; every firing
10% at 10/20/35/35/50. T01–T12: 3 right and 0 wrong everywhere; 73 units, with every firing 77–89.

**Decision by the protocol: keep the caps**, as nothing comes near +0.5 on the Final. Changed later the same day: see "Put into the code" below.
- Different rules: 5–10% is the same as the caps, because no lead on the clean Final reaches a cap and only 10 of 2,089 have a second rule of
  the same level. From 20% on it loses: the second independent signal is worth less, and that is the useful one.
- Every firing: many weak hits outweigh one strong one, the failure the caps prevent. It reaches 13 culprits by unit 177 instead of 11, but
  later (7–8 by unit 100 instead of 10), and loses most under moderate false alarms.

## Larger rule sets: the caps lose (exploratory, what-if)
The same Final with 10 invented level-2 rules, 10 seeds; better / worse = paired seeds against the caps.

| Scale | as is | 10 more rules: noise | weak signal (20% vs 10%) | good signal (40% vs 10%) | limit of level 1 / 2 |
|---|---|---|---|---|---|
| caps (now) | 7.80 | 6.93 | 7.18 | 7.98 | 2 / 6 |
| constant 10% | 7.80 | 7.30 (9/1) | 9.38 (10/0) | 12.37 (10/0) | 10 / 30 |
| accelerating 15% | 7.79 | 7.41 (9/1) | 8.85 (10/0) | 11.01 (10/0) | 3.17 / 9.52 |
| **accelerating 17%** | 7.77 | 7.41 (9/1) | 8.74 (10/0) | 10.73 (10/0) | **2.97 / 8.92** |
| accelerating 20% | 7.69 | 7.44 (10/0) | 8.57 (10/0) | 10.33 (10/0) | 2.73 / 8.18 |

- A cap makes every lead above it equal; decay still tells three signals from five. That matters with more RULES, not with more ledger
  lines: the Final has ten times the lines of practice and still no lead at a cap.
- Accelerating 17% (the k-th rule is worth base x 0.83^(k(k-1)/2)) is the mildest whole-percent scale whose sums stay below the next level
  (3 and 9) for any number of rules, so many weak signals never outweigh one strong one. A constant 10% breaks that at four signals.
- The extra rules are independent and invented. Real rules overlap, which will shrink the gain.

## Put into the code: accelerating 17%
Chosen by the user for larger rule sets, at a known cost of 0.03 today. `auditclue/evidence_scale.py` is the only place with the numbers; S3 and S7 both
use it. Control against the code with both gate fixes (implementation section of `PROTOCOL.md`):
- the implementation gives the same numbers as the patched variant on the Final: 7.77 clean, 6.55 at +50% false subjects, 7.41 / 8.74 / 10.73
  with 10 more rules;
- 46 runs (practice and T01–T12, loops and all documents, practice under noise): 117 right READY and 0 wrong before and after, the same units;
- gate stress test, six document sets: the same people READY, 0 wrong;
- 193 tests.

Points order document requests only; the gate does not read them. Difference from the caps: the limit is per level. Levels 1 and 2 together could not pass
8 before; now four level-2 rules and one level-1 rule give 9.19, above a single level-3 rule. No lead on the Final has more than two level-2 rules.
