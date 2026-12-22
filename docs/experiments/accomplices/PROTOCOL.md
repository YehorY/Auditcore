# Protocol: possible accomplices, suspicion spread along instructions

Written 2026-12-20, before the code. Base `6b043c7`.

## Seen before
An exploratory look at the neighbours of proven persons (4 accomplices of T01, T03, T11, T12; 43 innocents of T01–T12 and practice): common entries do not separate them
(AUC 0.5), the strength of the link does partly (0.78), and "got a message, executed or relayed it, asked nothing" hit all 4 and 2 innocents. So T01, T03, T11, T12 are
NOT a test of this rule, only a check that the code does what was seen.

## Rule
1. Source: a person the gate has put at READY_FOR_REVIEW or STRONG_CANDIDATE, on the entries cited for them.
2. Edge: a message from the source to Q on such an entry.
3. Q carried it out: prepared the entry, or after receiving it wrote about the same entry to a third person (relayed it).
4. Quenched: Q asked the sender a question about that entry afterwards.
5. Q is marked and becomes a source in turn, on the same entries. No threshold; the strength of the link (share of these entries with Q in the ledger / Q's share on
   all entries) is printed with the mark for the reader.
The mark is a separate table and a separate list in the summary. It changes no state, no evidence and no accusation.

## Checks
- Every state of every finding on practice and T01–T12 (loops and all documents) must stay identical.
- Marks on practice and T01–T12: accomplices and innocents, counted.
- **Placebo:** every person who wrote a message on any held entry is made the source, one at a time, on all their entries. The share of receivers that gets marked is the
  base rate of ordinary work. If real sources mark their receivers no more often than the placebo, the mark says nothing.
- Purchase priority (marked person's leads x the existing `partial_confirm_boost`) is a second, separate change: kept only if it finds more for no more units.

## Accept the mark if
states are identical, at least 3 of 4 accomplices are marked, no more than 2 innocents in all 13 companies, and the placebo rate is clearly below the real one.
There is no held-out accomplice: a pass means "consistent with what was seen and rare in ordinary work", not "validated".

# Part 2: the mark as a priority for document requests (written 2026-12-20, before its code)
The mark failed as a sign of guilt. The user's point: it may still say which documents to ask for next. That needs no verdict, only that the requests get better.

**Change**, `[prioritize] accomplice_priority = true`: an outside multiplier, no tier and no new constant. For a marked person with n proven entries carried out, m = 2 (prior + n) / (2 prior + n), the smoothing used for
schemes and groups (1.2 after one entry, 1.33 after two). A lead without held documents gets 1 + (m - 1) x the person's share of its entries (1 if they are its subject); the largest over the marked people, capped
by `max_reliability`.

**Arms:** off; on; placebo (the same multipliers go to as many random people who received a message and are not marked; 3 draws).
**Sets:** loops on T01–T12 (config: dynamic stop) and practice (stop 0 with cap 130, and dynamic); practice under 50% false subjects, 5 seeds, stop 0.
**Measured:** culprits READY + STRONG, true accomplices marked, units, units at each find, innocents.
**Keep it on if** against off it finds more (culprits found or true accomplices marked) for no more units, or the same for fewer units, adds no innocent READY or STRONG, and the placebo does not do the same.

# Part 3: a narrow follow-up request (written 2026-12-20, before its code)
Replaces part 2, whose code is removed. The user wants the mark to ask for documents, knowing that no state can change on these data (with all documents held no accomplice rises above SUSPICION).

**Change**, `[prioritize] accomplice_followups = true`. For a marked person, at most two requests ever, each in the place of the proven lead it serves:
1. one more entry of the SAME proven lead, while only one such entry is held: an entry the person prepared, or, if they only relayed, one prepared by the same clerk as the entry they relayed. Were they silent again?
2. their personnel file (through one payroll or expense entry, as the existing follow-up does), if it is not held. Do they gain anything themselves?
Nothing else of the person's work is touched.

**Arms:** off, on. **Sets:** loops on T01–T12 (config), practice (stop 0 with cap 130; dynamic stop), practice under 50% false subjects (5 seeds, stop 0).
**Keep it on if** no culprit is lost, no innocent becomes READY or STRONG, and it costs at most two units per marked person. What the extra documents show is reported for each person. No claim of a gain is made here.
