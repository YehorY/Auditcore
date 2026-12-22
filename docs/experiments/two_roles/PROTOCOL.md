# Protocol: two rankings of people, leader and helper

Written 2026-12-22, before the code. Base: `47e100c`. The user's idea: score every person on a lead twice, once by criteria of a leader and once by
criteria of a helper. A person gets the role with the higher score, the two roles exclude each other, and the fit to the role goes into the
final judgement as a criterion.

Difference from `../network_roles`, which failed: that was one scale over networks; here there are two competing scales, inside one lead.
S4 is not touched: it ranks document requests, this ranks people, after the documents are read.

## Definitions (fixed now, equal weights, no threshold)
For a person on a lead, over the entries of the lead whose documents are held. All criteria lie in 0..1; the score is the same
`hybrid_topsis_wpm` as in S4 with fixed bounds 0 and 1.

| leader | helper |
|---|---|
| benefit: they or their household are linked to whoever the entries pay (0 or 1) | carried out: share of the entries they prepared, approved or passed on |
| initiated: share of the entries where they were the first to write about it before posting to somebody who then carried it out, or a document names them in an initiating role (`ACTIVE_ARRANGEMENT_ROLES`) | on instruction: of those, share done after a message to them, before posting |
| control broken: share of the entries they approved against their own limit or alone, or with a control role in a document | silent: of the instructed ones, share without a question back |
| target: they met an own target (register or paid incentive statement) (0 or 1) | no benefit: 1 minus the leader's benefit |

Role = the higher score. Fit = score in the role minus the score in the other one. A person's value is their best lead.

## Data
T01–T12: 12 main culprits, 5 accomplices, 35 placed innocents, all other staff on a lead. Practice: 6 main culprits. Two states: all documents held;
the buying loop as the Final config runs it (practice: computed stop). Not a blind test. **Placebo**, 20 draws, all documents: the
entries of every lead are replaced by as many documented entries of the same journals that belong to no lead and no scheme.

## Measures
1. Roles: main culprits scored as leaders, accomplices as helpers; placed innocents by role.
2. AUC of the leader score, main culprits against everybody innocent on a lead; AUC of the helper score, accomplices against the same.
3. Does the second scale add anything: AUC of leader minus helper against AUC of leader alone, and the reverse for helpers.
4. Helpers around a proven or strong person only (same lead, carried out something on instruction, role helper): how many of the 5, how
   many innocents. This is the form that could go into the report as "involved, to be questioned".

## Accept if, with all documents held
- at least 9 of 12 main culprits are leaders and at least 4 of 5 accomplices helpers;
- both AUC at least 0.80, and at least 0.15 above their placebo;
- the second scale adds at least 0.03 to at least one of the two AUC and takes nothing from the other. Otherwise two rankings are not better than one;
- measure 4 finds at least 3 of the 5 in the loop, with at most 1 innocent on T01–T12 and at most 2 on practice.

If only the last condition holds, the mark for helpers may go into the report by itself, without the rankings. If nothing holds, nothing changes.
No outcome of this protocol lets a role make anybody READY.

# Part 2: the distance between places as a criterion of one final table

Written 2026-12-22, after the results of part 1 and before the code of part 2. Part 1 did not test the user's design: it used the difference of the two
scores *instead of* a final score, and its helper scale held criteria that fit nearly every clerk. The design is:
1. two preliminary TOPSIS tables over the same people, each with criteria that belong to one role only;
2. a person's place in both. Close places mean an unclear role, distant places a clear one, whichever it is;
3. this distance is one criterion of a final TOPSIS table with universal criteria, which ranks everybody.

## Definitions (fixed now; equal weights; `hybrid_topsis_wpm` everywhere)
People: everybody on a lead of the company, each with their best lead per table. Shares are over the lead's entries with documents.

| table | criteria |
|---|---|
| leader | benefit; initiated; control broken; own target met (as in part 1) |
| helper | done on instruction: share carried out after a written message to them; silent: share done so without a question back; for a leader: share done on a message from somebody with at least one leader criterion above 0; executed only: share they prepared or passed on but did not approve |
| final | evidence: points of the document evidence S7 recorded about the person themselves (0 if something clears them); money: log of the amount of the lead's entries they are tied to; presence: share of the lead's entries they are tied to; lead: points of the lead |
| final + role | the same plus role clarity = distance between the two places / (people - 1), ties at their mean place; its weight is the mean of the other four |

Role tables have fixed bounds 0..1; the final table takes its bounds from the company's people, as S4 does from its leads.

## Measures
Same cases and states as part 1. Guilty = main culprits and accomplices together (17), also apart. Nobody on a lead counts as last, in both arms alike.
1. AUC of the final table with and without the role criterion.
2. Guilty people placed above every innocent of their company, with and without.
3. **Placebo**: the role column shuffled among the people of each company, 500 draws. It keeps the extra criterion and its values and removes only whose they are.

## Accept if all hold
- all documents held: AUC (17 guilty) higher by at least 0.03 with the role criterion, and higher than in 95% of the shuffles;
- buying loop: AUC not lower, and measure 2 not lower;
- practice (6 culprits), both states: AUC not lower by more than 0.01.

If accepted, the final table goes into the S7 summary as an order of review for a person. It gives nobody a state; using it in the verdict would be
another step. If not, it is reported which of the two halves failed: the role tables or the distance.

# Part 3: a pool of roles, a pool of criteria, each person's own norm, and a network

Written 2026-12-22, before the code. The user's design, extended from part 2. T01–T12 have been looked at many times by now, so one variant is named primary and
the others are only described.

## Definitions (fixed now)
**Own norm.** A buyer always orders and a payments supervisor always overrides; that is their job. A sign counts only as far as it exceeds what the person does
elsewhere: share on the lead minus (presence on the lead x their rate on other documented entries they are tied to), not below 0. The rate is smoothed with the
average rate of the company, weight 2 entries (the prior S4 uses). Benefit, target and "for a leader" have no norm.

**Pool of criteria:** benefit, target, wrote first, named as initiator in a document, control broken, approved, on instruction, silent, for a leader, executed only, passed on.

**Pool of roles** (each takes its own criteria; equal weights):

| role | criteria |
|---|---|
| organiser | wrote first, target, control broken |
| beneficiary | benefit, target, named as initiator |
| approver | approved, control broken, for a leader |
| executor | on instruction, silent, for a leader, executed only |
| relay | passed on, silent, for a leader |

**Role clarity** = (mean place in the other roles - best place) / (people - 1).

**More than one role.** The role criterion is used on a lead only if at least two different roles are taken there by different people (a role is taken by the person with the
highest score in it, above 0). Elsewhere it is 0: one role alone is ordinary work.

## Arms
- 0: final table without a role criterion. 1: part 2 (two roles, no norm).
- **P (primary): five roles, own norm, clarity, only where two roles are taken.**
- Described only: P without the norm; P without the two-role condition; P with the best place instead of the clarity; two roles with the norm.
- **Network:** the whole pool of criteria (share and excess over the norm) -> organiser side / helper / nobody. 22 inputs, one hidden layer of 8, softmax, 8 seeds, L2.
  Trained on 11 companies, scored on the 12th; for practice trained on all 12. Its probability of "not nobody" is the fifth criterion in place of the clarity.
  Control: the same with the labels shuffled among the people of each training company, 10 draws.

## Accept P if all hold
- all documents: AUC of the 17 at least 0.03 above arm 0, not below arm 1, and above 95% of 500 shuffles of its column;
- loop: AUC and the number above every innocent not below arm 1;
- practice, both states: AUC not below arm 0 by more than 0.01.
The network replaces P only if it is above P in both states on T01–T12 and on practice, and above every draw of its control.

# Part 4: bring in the people who are on no lead

Written 2026-12-22, after part 3 and before the code. Part 3 left the table of part 2 as it is. In the loop five of the 17 are on no lead (T04, T09, T10 twice, T12), so
the best possible AUC there is 12/17 = 0.706 whatever the criteria are. The loop also stops after 6–10 of its 20–25 units.

## Change
Leads for objects no rule touches (`uncovered_branch`, ordered by the branch axis) and leads opened by links in the graph (`linked_leads`), both built earlier and
switched off because the gate could prove nothing more with them. The final table needs no proof, only the person on a lead.

## Arms, T01–T12 and practice, loops
- L0: the config. L1: the config without the computed stop (the whole budget of the case). L2: the new leads with the computed stop.
- **L3 (primary): the new leads and the whole budget.** L1 is its fair control: the same units without the new leads.
People are ranked by the table of part 2.

## Accept L3 if all hold
- at least 3 of the 5 absent people are on a lead;
- T01–T12: AUC at least 0.05 above both L0 and L1, the number above every innocent not below L0;
- the gate loses no culprit and names no innocent READY or STRONG on T01–T12, and on practice finds no fewer culprits than L1 and names no more innocents;
- the budget of every case is kept.
If L2 meets the same against L0, it is preferred, being cheaper.

# Part 5: people of the whole branch, not of the flagged entries

Written 2026-12-22, after part 4 and before the code. Seen in T04: the lead on the supplier holds the three flagged payments; the culprit ordered the service on other
entries of the same supplier, so nobody connects them with the lead, even with every document held.

**Change.** For the ranking of people a lead covers its whole branch: every entry of its subject (all entries of the supplier or customer, all pay and claims of the employee),
plus the flagged ones. Roles, evidence, money and presence are read over the branch entries whose documents are held. The table is that of part 2. The leads, the plan, the
purchases and the gate do not change.

**Accept if:** all documents: AUC of the 17 at least 0.03 above part 2 and the number above every innocent not below it; loop: neither below part 2; practice, both states: AUC
not below part 2 by more than 0.01. Shuffles of the role column as in part 2 (above 95%).
