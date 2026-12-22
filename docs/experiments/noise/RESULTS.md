# Noise resistance: this version against the test branch (2026-12-19)

Protocol: `PROTOCOL.md`, written before the run. Script: `run_noise.py`. `test` = `575a76e`, `now` = `94f8745`. Code unchanged.

**Verdict by the protocol: "more resistant" is NOT shown in general** (needed two kinds of noise of three). It is shown for one kind,
false alarms, and there the difference is large.

## Final, static plan of 177 units, mean culprits reached (10 seeds; retention against the clean run)
| Noise | test | now | now without the similarity axis | now better in |
|---|---|---|---|---|
| clean | 7.80 | 7.80 | 7.53 | – |
| 10 / 30 / 50% of flags lost | 101 / 99 / 98% | 99 / 100 / 101% | 99 / 101 / 102% | 2 / 6 / 7 of 10 |
| **25 / 50 / 100% false subjects** | **88 / 65 / 28%** | **93 / 85 / 64%** | 91 / 80 / 51% | **10 / 10 / 10 of 10** |
| 10 / 30 / 100 single-axis decoys | 100 / 100 / 102% | 100 / 100 / 100% | 100 / 100 / 100% | 0 / 1 / 0 of 10 |

Why: the test branch serves two queues before the ranking (level-3 rules, then one-person groups). False alarms fill them: 37 units
go there on clean data, 65 at 50% false, 98 at 100% (5 seeds). At 50% false it has reached 4.6 culprits by unit 100, this version 7.0.
The same queues put two sales culprits earlier on clean data, so the gain and the loss are one design choice.
The similarity axis adds part of the resistance (85% against 80%), by keeping ghost payees up.

## Practice, full loop with documents, cap 130 (5 seeds)
| | test: READY right / units | now: READY right / units | wrong READY |
|---|---|---|---|
| clean | 5 / 130 | 5 / 130 | 0 / 0 |
| 30% of flags lost | 5, 5, 5, 3, 5 / 48–81 | 5, 5, 5, 3, 5 / 91–105 | 0 / 0 |
| 50% false subjects | 4 in every run / 34–38 | 5 in every run / 130 | 0 / **1 run of 5** |

The fifth find costs more than it looks: the test branch stops at about 35 units, and by 38 units this version has 3–4 finds, not more.

## A wrong READY, found by this test: the gate, not the ranking
In one run an innocent person became READY. A real document shows a colleague's pay going to an account this person holds (an innocent
household case in the practice data); false `approval_over_limit` flags then supplied the "breach" and the "knowledge". The person
approved nothing: `s7_verify.py:577` accepts `is_subject` (being the subject of a flag) in place of an approver role.
- The same purchases given to the test branch's gate produce the same wrong READY. Without the false flags, neither does.
- With all 312 documents held, both versions give 6 right, 0 wrong in all 5 noisy runs: the document that clears the person is there.
So "0 wrong READY" holds on clean rules, not under false alarms with partial documents.
Fixed the same day, together with a second hole found while checking: `RESULTS_GATE.md`.

## Limits
Synthetic noise of our own design; a false flag lands on random entries and may be one a real rule could not raise. Static plan on the
Final. Both data sets were seen before.
