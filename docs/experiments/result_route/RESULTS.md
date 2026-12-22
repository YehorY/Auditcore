# The second gate path: frauds on the reported result (2026-12-20)

Protocol: `PROTOCOL.md`, written before the code. Code: `auditclue/result_route.py`, rule `result_lifted_by_journal`. Base `6403cc1`.

## The common pattern
An entry claims an event; the event has no independent trace; one person made it happen; it served them; it was not a slip. Small and large schemes are
proved by the same chain. Ghost payroll on the Final runs from 15 thousand to 721 thousand dollars with the same scheme. What changes is the third link: money
to an own account (first path, up to READY) or an own target met (second path, never above STRONG_CANDIDATE).

## Search: one rule
| | Entries | Flagged | Of them |
|---|---|---|---|
| Final | 460,795 | 85 journals, 13 approvers | the documented entries of all 4 culprits of this family; the two stock-count ones had no lead before |
| T01 | – | 3 | all 3 scheme entries |
| Practice | 45,165 | 5 stock count adjustments of one approver, nobody STRONG | – |

On the Final plan the two costs-as-assets culprits are reached at units 4 and 20 (before: 58, and not mapped). The mean over the old map stays 7.77. The two
stock-count culprits are only half found: their entries are flagged, but under the approver of the count, whose lead buys another entry first.

## Gate
| | all documents held | loop, `stop_floor` 0.10 (now) | loop, `stop_floor` 0 |
|---|---|---|---|
| T01 (looked at while building) | STRONG | – | STRONG |
| T05 (looked at while building) | STRONG | – | STRONG |
| **T03 (held out)** | **STRONG** | – | STRONG |
| **T11 (held out)** | **STRONG** | STRONG | STRONG |
| T02, T04, T06 (other families) | no change | no change | no change |
| READY on practice and T01–T12 | unchanged: 6 and 3, 0 wrong | unchanged: 5 and 3, 0 wrong | 3, 0 wrong |
| Innocents STRONG through this path | 0 | 0 | 0 |
| Units, T01–T12 (budget 270) | – | 73 | 169 |

Culprits of T01–T12 at READY or STRONG with all documents: 4 -> 8 of 17. In the loop: 3 -> 4 now, 7 with `stop_floor` 0.
Gate stress test with the new rule added, six document sets: 0 wrong READY, no new STRONG innocents.

## Accepted by the protocol; what is left
- In the loop three of the four new leads score 0.08–0.10 and stop at `stop_floor`, with 13–20 units of each budget unspent. `stop_floor` was not changed in this step;
  the last column is a check made after the results.
- The held-out cases are weaker than a blind test: I had read their short descriptions. All four come from one generator.
- On the Final nothing is proved: there are no documents. Practice has no culprit of this family, so it only shows that nobody innocent is hit.
- The instruction is recognised by the amount in the message. "Book the usual sum" would be missed.
- Not covered: sales booked early (T02), round trips (T04), stolen stock (T06), accomplices (5 of 17).
- Tests: 203, 10 of them new.
- Later the same day the 5% margin was replaced by "would the target have been missed without these entries", and a price of a unit was tried instead of
  `stop_floor`: `../dynamic_limits/RESULTS.md`.
