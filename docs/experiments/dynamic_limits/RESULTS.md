# Limits computed from the case instead of constants (2026-12-20)

Protocol and amendment: `PROTOCOL.md`. Principle: limits on the search follow the case, the requirements of proof do not.

| Limit | Constant | Replacement | Outcome |
|---|---|---|---|
| target met "narrowly" | 5% of the target | would it have been missed without the person's entries | **in the code** |
| stop threshold | `stop_floor = 0.10` | price of a unit: spent share x dry share x mean quality of the inspected leads | **on in `config/final.toml`** by the user's decision; `config/practice.toml` keeps 0 |
| damping of a one-person group | half after the first held entry, once per group | the group's own yield | tried, no gain, not in the code |

## Stop threshold: full loops
| Budget | Stop | T01–T12: READY + STRONG / units | practice: right READY / units |
|---|---|---|---|
| half (practice 60) | 0.10 | 3 + 1 / 73 | 4 / 28 |
| | 0 | 3 + 4 / 132 | 5 / 60 |
| | dynamic | 3 + 3 / 76 | 4 / 29 |
| **normal (practice 130)** | 0.10 | 3 + 1 / 73 | 4 / 28 |
| | 0 | 3 + 4 / 169 | 5 / 130 |
| | **dynamic** | **3 + 4 / 88** | **4 / 40** |
| double (practice 200) | 0.10 | 3 + 1 / 73 | 4 / 28 |
| | 0 | 3 + 4 / 169 | 5 / 136 |
| | dynamic | 3 + 4 / 131 | 4 / 56 |

No wrong READY anywhere, also under 50% false subjects on practice (5 seeds; stop 0: 5 of 6 at 130 units, dynamic: 4 at 41–45). On T01–T12 no innocent is STRONG;
on practice 4 with stop 0 and 1 with the other two.

**Verdict by the protocol: not accepted**, because it finds one culprit fewer than stop 0 on practice. Against the 0.10 that `config/final.toml` had it finds three more on
T01–T12 for 15 more units and the same four on practice for 12 more.

**Decision of the user (2026-12-20):** on in `config/final.toml` instead of 0.10, knowing that it does not buy the weak tail. The loops run from the config repeat the measured ones
(88 units, identical findings), and the static plan of the Final is unchanged (7.77).

## Why the fifth practice culprit is lost
His lead starts at rank 76. By round 5 nearly all documents of its scheme (`phantom_supplier`) were dry, the scheme multiplier fell to 0.55 and the lead to 0.052, the lowest
reliability. With stop 0 he is found at 55–60 units from rank 104: by buying weak leads one after another, not by the ranking. The next 70 units find nobody. The same trace with
the group change: the lead still falls in round 5, through the scheme's own yield. So no threshold taken from the case keeps him without paying for the weak tail.

## Narrow target
With all documents held the four culprits of the second path keep STRONG, READY is unchanged, no innocent is added. The check can miss a motive when only a part of the
person's entries has been bought; then two entries are still enough by repetition.

Tests: 212. Still constant, not examined: the stop after three dry rounds and 25 dry units, one entry per subject, the acceptance threshold of the similarity network. Fixed on purpose: the
three parts of the gate and the limit at STRONG.

## The same comparison on the current version (2026-12-22)
The counts above are from the version of 2026-12-20. Since then the plan also asks for follow-up documents about people who carried out a proven entry. The loops of `../two_roles`
(part 4, arms L0 and L1) repeat the comparison: T01–T12 94 units with the computed stop and 175 without it, the same 7 culprits, no innocent STRONG; practice 40 units and 4 culprits against 130
units and 5, innocents STRONG 1 and 4. The README quotes these.
