# Protocol: is this version more resistant to noise than the test branch?

Written 2026-12-19 before the run. Arms: `test` = test branch `575a76e`, `now` = `94f8745`, `now-noaxis` = the same with the
similarity axis off. S2 and S3 are identical files in all arms, so every arm gets exactly the same noisy leads. Offline, code unchanged.

## Noise (same seeds in every arm)
- `drop`: each flag is lost with probability 10 / 30 / 50%. Missed detections.
- `false`: for every rule, 25 / 50 / 100% extra false subjects, each with that rule's usual number of flags per subject, on random
  entries of people and counterparties that belong to no known scheme. False alarms.
- `spike`: 10 / 30 / 100 innocent leads get the largest exposure or the largest flag count of the whole ranking. Single-axis decoys.

## Part 1, Final, static S4 plan of 177 units, 10 seeds per level
Metric: mean number of culprits reached over units 1..177 (as in `../similarity/PROTOCOL.md`). Retention = noisy mean / clean mean.

## Part 2, practice, full loop with documents, batch 5, cap 130, 5 seeds
`drop` 30% and `false` 50%, arms `test` and `now`. READY right, READY wrong, units at the third find.

## Reading the result
"More resistant" needs, at the middle level, retention higher by at least 5 points in at least two of the three kinds, with at
least 8 of 10 paired seeds in favour. Wrong READY under noise in either arm is reported whatever the ranking does.
