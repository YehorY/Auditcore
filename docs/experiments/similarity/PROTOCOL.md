# Protocol: Siamese axis — training on confirmed cases and weights in the S4 arbitration

Written 2026-12-19 before training and before the sweep. Code under test: HEAD `5694813`, unchanged; variants are patched in
memory by `run_similarity.py`. Offline, no units, no Gemini calls. Integration checks (weight 0, repeatability, effect on
`stop_floor`) were done before this file and are reported separately.

## Training sets (payroll payees, class `ghost_payroll`)
- `P`: practice, 2 confirmed ghosts (the library in the repository).
- `F`: Final, 22 payees of confirmed ghost schemes.
- `PF`: both companies, each in its own quantiles.

Training variants, one change at a time: `self` (current: anchor and positive are two noisy copies of one example) and `pair`
(anchor and positive are noisy copies of two different examples). Same network, epochs, seeds and threshold rule.

Other classes (claimants, suppliers, wires): network level only, on the saved descriptors of both companies, both directions.
audit_core has no extractor for them; they are considered for S4 only if they pass here.

## A company never tests a library that has seen it
`P` -> Final, T01–T12. `F` -> practice, T01–T12. `PF` -> T01–T12 only.

## Level 1, the network
Rank of every confirmed entity among all entities; AUC; hits in top 30; accepted true / false at the learning company's own
threshold. Baselines: nearest neighbour on raw quantiles (is a network needed at all?) and random (AUC 0.5).
A class passes if AUC >= 0.90 in both directions and at least half of the accepted entities are true.

## Level 2, the arbitration
Share of the axis: 0 (off), 0.05, 0.10 (current), 0.15 (cap), 0.20, 0.30. Shares above 0.15 lift the cap in memory only.
- Final, library `P`: static S4 plan of 177 units. A culprit is reached when a paid step serves a hypothesis on a subject of
  their scheme (ghost -> creator, supplier, customer, or the person), map from `cortea/docs/probes/ranking_vs_answers_probe.py`
  (19 culprits; one has no mapped subject). Looser than `protocol_final_s0_s4.md`, which needed the person as a candidate.
  Primary metric: mean number of culprits reached over units 1..177. Also at 20/40/60/100/177. Random order as the floor.
- Practice, library `F`: full loop with documents, batch 5, cap 130. Units at each find.
- T01–T12, every library that accepts anyone there: full loop, READY right / wrong, units.
Base weights, one at a time x0.5 and x2 (points, exposure, linked, density), axis at 0.10, same three sets.
Reference: the test branch `575a76e` with its own config on the Final plan.

## Decision rule
Change a setting only if it raises the Final primary metric by at least 0.5 culprits AND loses no READY and adds no wrong READY
on practice and T01–T12. These sets have been looked at before, so a pass means "worth a new blind test", not "proven".

## Amendment 1 (2026-12-19, after building the libraries, before any test result)
The shipped reliability rule rejects both new libraries: it takes the WORST leave-one-out rank, and 1 of the 22 Final ghosts is
atypical (rank 345 of 2,496; the other 21 rank 1–13). So `F` and `PF` would never act. They are tested with the class forced on;
the shipped verdict is kept in the library file as `own_verdict` and reported as a finding about the rule.

## Amendment 2 (2026-12-19, AFTER the first results; exploratory, not pre-registered)
Library `F` ranks both practice ghosts 1st and 2nd of 350 and still accepts neither: the threshold is the most similar
non-example of the learning company, an extreme value that only grows with company size. Variant `self-q`: the threshold is the
0.99 quantile of the learning company's non-examples. 0.01 is the existing `RELIABLE_SHARE`, not a tuned number. Same shares,
same sets, same decision rule.
