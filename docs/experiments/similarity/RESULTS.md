# Siamese axis: integration, training on confirmed cases, weights (2026-12-19)

Protocol and amendments: `PROTOCOL.md`. Script: `run_similarity.py`. Code under test `5694813`, not changed. 240 loop replays, 0 failed.

## Integration in S4: works, three weaknesses
- Share 0 gives the same ranking as the axis switched off; a repeated call gives the same values; 0.75 s per call on 1.08M lines.
- The value is 0.983–0.997 for everybody accepted and 0 for the rest: in effect a yes/no flag, not a degree.
- The axis lowers every lead that is not similar, so fewer pass `stop_floor = 0.10`: 667 leads without it, 624 at 10%, 439 at 30%,
  80 at 50%. The floor does not mean the same thing with and without the axis.
- Both acceptance rules use an extreme value, so more data makes them stricter. The threshold is the most similar non-example, and
  the class is reliable only if the WORST example ranks in the top 1%. A library of 22 confirmed ghosts is rejected because of one
  atypical case (rank 345 of 2,496; the other 21 rank 1–13).

## Level 1: the network
| Train -> test | nearest neighbour AUC | network AUC | true in top 30 | accepted, of them true |
|---|---|---|---|---|
| ghosts, practice (2) -> Final (22 of 2,496) | 0.987 | 0.998 | 21 | 36, 21 |
| ghosts, Final (22) -> practice (2 of 350) | 1.000 | 1.000 | 2 (ranks 1 and 2) | below half of the networks: none |
| ghosts, practice -> T10 (2 of 23, another kind of ghost) | 0.60 | 0.84 | – | none |
| ghosts, Final -> T10 | 0.86 | 0.94 | – | none |
| claimants, practice -> Final / back | 0.84 / 0.99 | 0.85 / 0.90 | 0 / 1 | not usable |
| suppliers, practice -> Final / back | 0.71 / 0.76 | 0.83 / 0.89 | 0 / 1 | not usable |
| wires, practice -> Final / back | 0.69 / 0.90 | 0.90 / 0.84 | 0 / 2 | not usable |

By the protocol (AUC >= 0.90 both ways, half of the accepted true) no class passes with the shipped threshold; ghosts fail only on
acceptance. Training on 22 cases instead of 2 improves the order on T10. Pairing different examples (`pair`) changes nothing
material. For ghosts the gain over a plain nearest neighbour is small.

## Level 2: weights in the arbitration
Final, static plan of 177 units: mean culprits reached over the plan (of 19 mapped) and at 20/40/60/100/177 units.

| Share | shipped threshold | threshold at 1% |
|---|---|---|
| 0 (off) | 7.53 (2/3/6/10/11) | – |
| 5% | 7.73 | 7.73 |
| **10% (now)** | **7.80 (3/5/6/10/11)** | 7.80 |
| 15% | 7.84 | 7.57 |
| 20% | 8.03 (3/5/5/10/12) | 7.20 |
| 30% | 7.99 | 6.79 |
| random order | 1.68 | |

Practice, library trained on the Final. Shipped threshold: nobody accepted, every share gives the same 5 of 6 at 5/15/30/35/55.
Threshold at 1% (both ghosts accepted, plus one other person): the ghost-payroll culprit is found at unit 35 without the axis, 40 at
10%, 30 at 15–20%, 15 at 30%. Still 5 of 6, 130 units, 0 wrong.

T01–T12: nobody accepted by any library, so the axis does nothing: 3 right READY, 0 wrong, 73 units in every variant.

Base weights, one at a time (axis at 10%; on practice the axis is off):

| | Final mean (now 7.80) | T01–T12 units (now 73; READY 3 right, 0 wrong in all) | practice, last find (now 55; 5 of 6 in all) |
|---|---|---|---|
| points x0.5 / x2 | 7.98 / 7.26 | 76 / 47 | 55 / 55 |
| exposure x0.5 / x2 | 7.33 / 8.10 | 73 / 76 | 50 / 60 |
| linked x0.5 / x2 | 7.84 / 7.90 | 75 / 61 | 55 / 55 |
| density x0.5 / x2 | 7.72 / 7.55 | 56 / 78 | 60 / 50 |

**Decision by the protocol: change nothing.** No setting raises the Final metric by 0.5 (best: exposure x2, +0.30), and no weight
changes who becomes READY anywhere.

## Reference: the test branch `575a76e`, own code and config, same Final data and metric
Mean 7.80 (2/5/7/11/11), plan of 127 units. This version: 7.80 (3/5/6/10/11), 177 units. The single ranking does not beat the
branch on the clean Final. The count is the same, the people are not: 10 in common, the branch adds an expense-claim culprit, this
version a self-funded-sales one. Under false alarms the two differ: see `../noise/RESULTS.md`.

## Limits
- Static plan on the Final: no documents, no feedback. All sets were seen before; nothing here is blind.
- "Reached" means a paid step serves a subject of the scheme. It is looser than `stats/protocol_final_s0_s4.md`, which asks for the
  person as a candidate (7 of 20 there): a ghost employee counts for the person who created the ghost.
- The 1% threshold was tried after the first results.
