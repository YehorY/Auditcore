# Two rankings of people, leader and helper: results (2026-12-22)

Protocol: `PROTOCOL.md`, written before the code. Code: `roles.py`, `measure.py`, `summary.py`. One bug was fixed after a look at T01 and before the
full run: a helper who passed an instruction on was not counted when the clerk wrote back to them.

| Condition (all documents held) | Needed | Measured | |
|---|---|---|---|
| main culprits scored as leaders | 9 of 12 | 4 (6 as helpers, 2 on no lead) | **no** |
| accomplices scored as helpers | 4 of 5 | 4 (1 on no lead) | yes |
| AUC of the leader score / helper score | 0.80 | 0.81 / 0.80 | yes |
| ... above the placebo | by 0.15 | 0.51 / 0.24 | yes, but see below |
| the second scale adds to one AUC and takes from none | +0.03 | leader 0.81 -> 0.78, helper 0.80 -> 0.80 | **no** |
| helpers around a proven or strong person, buying loop | 3 of 5, at most 1 innocent (practice 2) | **3 of 5, 0 innocents; practice 1** | yes |

**Verdict: the two rankings are not adopted. The mark for helpers goes into the report by itself**, as the protocol allows for this case.
`[verify.accomplices] enabled = true` in both configs: the S7 summary lists them under `possible_accomplices` with the note whom to ask first. They get no
finding and no state; findings and units of the loops are identical with and without it. With all documents 4 of the 5 are listed.

## Why two scales are not better than one
Main culprits often do the work themselves: they ask for the entry and approve it. On the helper scale that looks like a good helper, so the two roles do
not exclude each other. And two of its criteria, carrying out entries and having no benefit, are true of nearly every clerk.

## The placebo was too low
A culprit who is on no lead counts as the lowest score, and with random entries they are often on none. Among people who are on a lead: leader 0.97 against
a placebo of 0.87, helper 1.00 (4 people) against 0.60 (2 people). The gap for the leader score is 0.10, not 0.30.

## Seen afterwards, not tested
In the buying loop the leader score puts the main culprit strictly first in their company in 8 of 12 companies, one more than the gate finds: T02, a
salesman who released held goods and met his own target by it. All 8 show at least two different signs of a leader (benefit, initiated, broke a control,
met an own target), and no innocent of T01–T12 does. With all documents held one does (the supervisor of T07); on practice one in the loop and three with all
documents, and two proven culprits there show only one sign. T02 was seen before, so this needs its own protocol before it is used.

# Part 2: the distance between places as a criterion of one final table (2026-12-22)

Protocol: `PROTOCOL.md`, part 2, written before the code. Code: `final_table.py`; later checks: `variants.py`.

| | without the role criterion | with it | role column shuffled (mean; 95%) |
|---|---|---|---|
| T01–T12, all documents: AUC of the 17 guilty | 0.642 | **0.670** | 0.631; 0.658 |
| ... guilty above every innocent of their company | 4 | **10** | 6.0; 8 |
| T01–T12, buying loop: AUC | 0.631 | **0.652** | 0.620; 0.648 |
| ... guilty above every innocent | 9 | **11** (8 main, 3 accomplices) | 10.0; 11 |
| practice, all documents: AUC / above | 0.717 / 0 of 6 | 0.747 / 2 | 0.708; 0.753 |
| practice, buying loop: AUC / above | 0.617 / 0 of 6 | 0.611 / 2 | 0.611; 0.660 |

| Condition | |
|---|---|
| all documents: AUC higher by at least 0.03 | **no: 0.028** |
| ... and higher than 95% of the shuffles | yes, 99.8% |
| loop: AUC and the number above every innocent not lower | yes |
| practice: AUC not lower by more than 0.01 | yes, +0.030 and -0.006 |

**By the rule: not accepted, by 0.002.** The threshold was not moved. Nothing reads the table; whether to show it as an order of review in spite of this is the
user's decision.

## What it shows
- **The design works better than part 1 suggested.** With criteria that belong to one role only, the criterion places people correctly, and it is the person it
  belongs to that matters, not the extra column. The gain is about the same at half and at double weight.
- **Both tables are needed.** With only the leader's or only the helper's place in the final table, 9 or 10 guilty are above every innocent in the loop, against 11.
- In the loop the table puts 8 of the 12 main culprits above every innocent of their company; the gate names 7 of them. The new one is T02.
- The AUC stays low because the guilty who are on no lead (T04, T09, T10) count as last, and no order of people can help them.
- **Close places do not always mean an unclear role.** The accomplice of T11 approved their own entries on instruction: third as a leader, first as a helper, and the
  criterion lowers them. Tried afterwards: the better of the two places instead of the distance gives 0.68 and 11, in both states. It needs its own protocol.
- On practice the effect is weak: one culprit is on no lead, and three have the same signs as ordinary staff.

# Parts 3–5: attempts to raise the AUC further (2026-12-22)

Protocols: `PROTOCOL.md`, parts 3, 4 and 5, each written before its code. **None is accepted; the table of part 2 stays.** AUC of the 17 guilty of T01–T12, and how many stand
above every innocent of their company:

| | all documents | loop | practice, all documents / loop |
|---|---|---|---|
| part 2 (two roles, distance of places) | 0.670, 10 | 0.652, 11 | 0.747 / 0.611 |
| part 3: five roles, own norm, only where two roles are taken | 0.590, 5 | 0.556, 9 | 0.783 / 0.599 |
| two roles with the own norm | 0.663, 8 | 0.639, 11 | 0.717 / 0.636 |
| small network, trained on the other 11 companies | **0.728, 11** | **0.676, 11** | 0.707 / 0.586 |
| the network with shuffled labels (mean of 10) | 0.517, 3.8 | 0.545, 7.1 | 0.688 / 0.610 |
| part 4: leads from branches and links, whole budget (270 units, before 94) | – | 0.661, 9 | – / 0.702 (0.719 for the same units without them) |
| part 5: people of the whole branch | 0.574, 4 | 0.627, 11 | **0.975** / 0.601 |

- **More roles are worse.** With five roles an ordinary buyer or approver fits one of them well, so a clear role stops meaning anything.
- **The own norm does not help.** Few documents are held about a person's other work, too few to say what is usual for them.
- **The network learns something real** (far above its control) on companies of the same generator, and nothing that carries over to practice. 17 examples from one
  generator are not enough; it would need companies from elsewhere.
- **In the loop the ceiling is 12/17 = 0.706**, because five of the guilty are on no lead. Part 2 is at 0.652. Better criteria can no longer gain much there.
- **New leads bring in one of the five** (T09) for three times the units, and 11 innocents become STRONG: in every company the chief executive, whose personnel file names no
  manager. **The gate reads that as a contradiction. A defect** (fixed the same day: `../no_manager/RESULTS.md`); with the config as it is these leads do not open.
- **Whole branches** help greatly on practice with every document, and hurt on T01–T12, where all the ordinary staff of a supplier come in with them.

These are the third to fifth rounds on the same 12 companies. Further tuning on them would fit the companies, not the task.

# In the pipeline
By the user's decision the table of part 2 is shown although it missed its threshold by 0.002: `auditclue/people.py`, table `people`, `review_order` in the S7 summary (first 20). It
gives nobody a state. Checked: the scores equal the measured ones for everybody in all 13 companies and both states; findings and units of all loops are unchanged.
