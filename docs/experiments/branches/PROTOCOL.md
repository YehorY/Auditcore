# Protocol: unusual branches as a source of leads

Written 2026-12-21, before the code. Base: `6b043c7` + the accomplice follow-up (not committed). Idea: the user's design (source x target x time; compress a branch into a profile,
pick the hottest, unfold it into one entry). Exploratory look already made on all sets (`audit-core` memory, cube probe): the object of the scheme was in the top 5 of ~50 for
10 of 17 on T01–T12, including T02, T04, T06, T09; on the Final suppliers and customers at 57–309 of 12,482, ghosts and expense claims at chance. So T01–T12 are NOT a blind test.

## Change (one): S2 rule `unusual_branch`, level 1
- Every entry gets an object: the named party, else the employee, else the pair of accounts it moves money between (debit <- credit), so journals fit too.
- Profile of an object (all its entries): total amount, mean amount, share self-approved, irregularity of the gaps between dates. Each becomes its rank among objects of the same
  kind (suppliers among suppliers, pay among pay, journals among journals); the score is the mean of the four ranks.
- Flagged: objects above the upper fence of their own kind (Q3 + 1.5 IQR, the usual box-plot fence), all their entries. Subject: the party, the employee, or for a journal its approver.
- Level 1: it only opens leads; points 1, the gate does not use it. No new axis, no weight, no tier.

## Arms and sets
Off and on. Loops on T01–T12 (config) and practice (stop 0, cap 130; dynamic stop); practice under 50% false subjects (5 seeds, stop 0); gate stress test (6 document sets); Final static plan:
culprits reached over 177 units (map of `similarity/`) and how many new leads.

## Keep it on if
it finds more culprits (READY or STRONG) on T01–T12 or practice for at most proportionally more units, or reaches more on the Final plan, adds no wrong READY anywhere and no innocent STRONG, and does not
lose a culprit. Otherwise it stays in the code, off, with the numbers.

# Variant B (written 2026-12-21, after the fence failed, before its code)
The exploratory look worked by the ORDER of branches. So no cut at all:
- **Leads:** every object that no other rule touches gets a lead through ONE entry, its largest (rules `uncovered_branch` for parties, `uncovered_branch_people` for employees and journals; level 1, run last).
  One entry, not all: all of them would add about 450 thousand flags on the Final, and the plan buys one entry per lead anyway.
- **Axis:** `branch` = the largest branch score among a lead's entries (the mean of the four within-kind ranks, as in the look), a criterion of the one TOPSIS ranking with the fixed range 0..1, for every lead.
  Its weight is the mean of the four existing weights: no number of its own.
- **How many are bought:** the dynamic price, as now.
The fence rules of the first variant are replaced. Arms, sets and the rule for keeping it on as above; in addition: no culprit found today is lost, and the time of S2–S4 on the Final is reported.
