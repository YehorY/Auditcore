# Protocol: limits computed from the case instead of constants

Written 2026-12-20 before the code. Base: `6403cc1` + the second gate path (not committed).

Principle: limits on the SEARCH (how much to spend, when to stop, what counts as "narrowly") follow the data of the case. What counts as PROOF does not: the
same evidence must lead to the same state in every company and at every budget. The parts of the gate, their number and the cap at STRONG stay fixed.

## 1. Stop threshold -> price of a unit
`stop_floor = "dynamic"`: price = spent share of the budget x share of inspected leads without a document confirmation x mean score of the inspected
leads, taken at reliability 1. A lead is planned while its score is at least the price. Nothing read yet, or every document confirms: price 0. Budget nearly
spent and nothing confirmed: a lead must be as good as the average one already bought. No free parameter.

## 2. Narrow target -> would the target have been met without the entries
`narrow_margin` (5%) is removed. effect = profit raised by the held, contradicted entries on which the person acted. Money target: motive if effect >= reported - target.
Other units (percent, per share; also any figure smaller than the entry itself, which cannot be money): motive if effect / revenue >= (reported - target) / target. Profit is below revenue, so this understates the effect and can only
miss a motive, not invent one.

## Sets and arms
Stop: fixed 0.10, fixed 0, dynamic, on T01–T12 (own budgets, and the same halved and doubled) and practice (cap 60, 130, 200), full loops.
Practice under 50% false subjects, 5 seeds, fixed 0 and dynamic. Narrow target: all documents held, practice and T01–T12.

## Accept if
1. dynamic finds no fewer culprits (READY or STRONG) than fixed 0 on T01–T12 and practice at the normal budgets, for fewer units in total;
2. no new innocent READY or STRONG, and READY with all documents unchanged;
3. the four culprits of the second path keep STRONG with all documents after change 2.
Otherwise it is reported and not put into the configs.

## Result of the first run and amendment 1 (2026-12-20, before the new code)
Condition 1 failed: T01–T12 7 culprits for 88 units against 169, but practice 4 of 5. Trace: the fifth culprit's lead falls from 0.177 (rank 29) to 0.052 in
round 4, long before the price reaches it. The cause is another constant: once a group of one person has a held entry, every other lead of the group
is halved, once per group it belongs to (`dry_lead_factor`, `max_entries_per_actor_group`).

Change 3, `group_damping = "dynamic"`: the group multiplier is the group's own yield, 2 (prior + confirmed) / (2 prior + inspected), at most 1, with the
smoothing already used for schemes (`reliability_prior` = 2): 0.80 after one dry lead, 0.67 after two, 0.57 after three, back up when documents confirm. A lead in
several groups takes the worst one, not the product. Same sets and the same acceptance rule, for the price together with this change; the group change
is also run alone with stop 0 and 0.10.
