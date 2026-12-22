# Unusual branches as a source of leads (2026-12-21)

Protocol: `PROTOCOL.md`, written before the code. Rules `unusual_branch` (parties) and `unusual_branch_people` (employees, journals), **off** in both configs.

## The pre-registered rule fails before any loop
| | objects | flagged | scheme entries flagged |
|---|---|---|---|
| T01, T02, T04, T06, T09, T10 | 49–53 each | 0–1 each | **0** of 50 |
| practice | 1,443 | 3 | – |
| Final | 12,482 | 37 (38 subjects) | none of the culprits' subjects |

Why: the score is the mean of four ranks. A branch unusual on one measure and ordinary on the others averages out, so the box-plot fence (Q3 + 1.5 IQR) is almost never crossed.
In the exploratory look what worked was the ORDER of branches, not a cut. The fence was fixed before the run and is not tuned afterwards, so the loops of the protocol were not run.

What would follow from the look, and is a different change with its own risk: every object as a lead, ordered by a branch axis in TOPSIS, with the dynamic price deciding how many are bought.
That adds thousands of leads on the Final and changes the reference bounds of the whole ranking, so it needs its own protocol and a check that today's finds are kept.

# Variant B: a lead for every uncovered object, ordered by the branch axis (2026-12-21)
Rules `uncovered_branch(_people)` + `[prioritize] branch_axis`, **off** in both configs (protocol: `PROTOCOL.md`, variant B).

| set | off | on |
|---|---|---|
| T01–T12, config | 7 culprits, 0 innocents, 94 units | 7 (the same), 0, **121** units |
| practice, stop 0, cap 130 | 5 culprits, found at units 5/10/25/30/60 | 5, at 10/20/25/30/55 |
| practice, dynamic stop | 4 at 40 units | 4 at 40 |
| practice, 50% false subjects, 5 seeds | 5 each, 0 wrong READY, 4–5 innocent STRONG | 5 each, 0 wrong READY, 3–5 innocent STRONG |
| gate stress test, 6 document sets | 0 wrong READY | 0 wrong READY, the same culprits READY |
| Final plan, 177 units | 12 of 20 reached, mean 8.67 | 12 of 20 (the same), mean 8.62; leads 2,091 → 12,139 |

On the Final one culprit moves from step 105 to 15, five others move 10–20 steps later; S2 takes 16 s instead of 7.
T02, T04, T06, T09, the ones the exploratory look ranked high, are still not found: their branch becomes a lead, but the loop buys it and the gate has no rule to prove anything with.
So a lead is not what they lack; the missing part is the proof (scheme knowledge), as in `audit-core-why-not-all`.

**Verdict by the rule written before the run:** no more culprits on any set, more units on T01–T12, so it stays in the code, off. Nothing got worse on safety.
