# Two fixes of the S7 gate (2026-12-19)

Protocol and amendment: `PROTOCOL_GATE.md`. Scripts: `compare_gate.py`, `stress_gate.py`. Base `94f8745`.

1. **A control flag is a breach only for the approver.** `self_approval` and `approval_over_limit` flags count only on entries the ledger says the
   person approved.
2. **Knowledge by repetition needs repeated contradicted acts.** A level-2 contradiction (a price, a missing time record) must be recorded on at least
   two entries where the person acted; a level-3 one (money to an unknown account) is enough once.

| | base | fix 1 | fixes 1 + 2 |
|---|---|---|---|
| Clean loops and all documents, practice and T01–T12 (26 runs) | – | every finding identical | every finding identical |
| Practice loops, false subjects +50%, 10 seeds: right / wrong READY | 50 / 1 | 50 / 0 | 50 / 0 |
| Practice loops, false subjects +100%, 10 seeds | 50 / 1 | 50 / 1 | **50 / 0** |
| Stress test, all documents and five random halves: people wrongly READY | 2 | 2 | **0** |
| the same, true READY on clean rules (six document sets) | 6/3/5/2/4/5 | same | same |
| Tests | 182 | 184 | 187 |

Stress test: 16 of the 17 rules, one at a time, falsely flag every innocent who has entries that rule looks at (13–660 subjects);
`staff_paid_outside_payroll` had nobody to flag.

The first form of fix 2 (every contradiction must repeat) lost a true READY on three of the five halves and was amended. In the final form one
difference is left: on one half a culprit was READY only with the help of false flags on suppliers; without them he is not READY in any version.

Limits: practice is the only company here with real documents, so "0 wrong" is about its innocents. Not covered: a false control flag on an entry the
person did approve; an innocent requester whose supplier's payment somebody else redirected. One full test run crashed with a Python fatal error in its first seconds,
right after WSL had restarted; the same tests then passed twice, the cause was not found.
