# Does the ranking matter, and does TOPSIS beat a one-line formula? (2026-12-22)

A check made while verifying the README, not a pre-registered test. Script: `compare_orders.py`. The same 2,091 leads of the Final, the same
plan builder, 177 units (what the team spent at the hackathon; there was no such limit), only the order of the leads differs.
Free data only, answers known. Reached = a paid step serves a lead on one of the culprit's subjects (of 20).

| Order | after 20 / 40 / 60 / 100 / 177 units | mean over the plan |
|---|---|---|
| TOPSIS x WPM with the similarity axis (the config) | 2 / 6 / 7 / 11 / 12 | 8.67 |
| TOPSIS x WPM | 2 / 4 / 7 / 11 / 12 | 8.34 |
| points x log(1 + exposure) | 4 / 7 / 7 / 11 / 11 | 8.28 |
| points | 0 / 7 / 7 / 11 / 11 | 8.20 |
| exposure | 6 / 8 / 8 / 8 / 10 | 7.81 |
| random, mean of 20 | 0.4 / 0.8 / 1.2 / 2.4 / 3.9 | 2.07 |

- Ordering the leads matters: any sensible order reaches about three times as many culprits as a random one.
- On clean data the method hardly does: TOPSIS x WPM is level with a one-line formula (8.34 against 8.28). What it is for shows when a criterion fails, see below.
- One ledger, one answer key, no noise.

# When a criterion fails, and when criteria are added (2026-12-22)

Protocol: `PROTOCOL.md`, written before the code. Code: `robustness.py`, `robustness_table.py`; 1,230 plans. Mean number of culprits reached over the plan; a random order gives 2.07.

| | TOPSIS x WPM | points x log(amount) | product of 4 | weighted sum | TOPSIS alone | WPM alone |
|---|---|---|---|---|---|---|
| clean | 8.34 | 8.28 | 8.43 | 7.88 | 7.72 | 8.36 |
| failures of points and amount, mean | **7.01** (84%) | 6.49 (78%) | 6.96 | 6.77 | 6.57 | 7.00 |
| failures of all four criteria, mean | **7.65** (92%) | 7.39 (89%) | 7.44 | 7.25 | 7.10 | 7.64 |
| worst single failure | **4.37** (52%) | 2.75 (33%) | 2.86 | 4.57 | 3.02 | 4.70 |
| 1 / 3 useless criteria added | -0.57 / -0.44 | -1.24 / -0.70 | +0.20 / +0.68 | -0.56 / -0.26 | -0.40 / -0.13 | -0.46 / -0.39 |
| 1 / 3 useful criteria added | **+2.01 / +4.00** | +1.09 / +2.82 | +1.55 / +3.22 | +2.33 / +4.38 | +2.27 / +4.39 | +2.06 / +4.00 |

| Condition of the protocol | |
|---|---|
| failures of points and amount: at least 0.5 more than the formula | yes, 0.52 |
| ... more in at least 8 of 10 seeds | yes, 10 of 10 (0.97 on average without "off", which has no seeds) |
| the worst failure not worse than that of the formula | yes, 4.37 against 2.75 |
| useful criteria gain at least as much, useless ones cost no more | yes, for 1 and for 3 |

**Both claims hold.** The comparison on clean data hid what the method is for.

- **Failure of amount, repetition or connections costs at most 6.4%** (8.34 -> 7.81), whichever way it fails.
- **Points are the weak spot.** They carry most of the information, and when they are garbage, spiked or gone the result falls by 32–48%. It stays at least twice a random order. If they are
  switched off for everybody the formula is better (7.81 against 5.66): it falls back to the amount alone, while the program spreads over three weaker criteria.
- **Most of this comes from the weighted product.** WPM alone is level with the combination; TOPSIS alone is weaker in every row but the added criteria. The product of the 4 criteria
  without scaling is as good on average, but a wrong unit in the points breaks it (2.86).

One ledger with known answers; the failures and the added criteria are artificial.
