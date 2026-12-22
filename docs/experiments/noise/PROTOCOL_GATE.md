# Protocol: a control-rule flag is a breach only for the person who approved the entry

Written 2026-12-19 before the change. Base `94f8745`.

## Defect
`s7_verify.py` builds `ruled_breach` from control-rule flags (`self_approval`, `approval_over_limit`) without checking that the person
approved the flagged entries; for the subject of a person lead the flag alone is enough. A false flag plus one real document about an
innocent household account gave a wrong READY (`RESULTS.md`).

## Change (one)
A control-rule flag counts for `ruled_breach` only on entries where S1 records the person as approver. Documented breaches, delegations,
roles, evidence rows and points stay as they are.

## Controls, before and after
1. New tests: a false flag on a non-approver gives no breach (must fail before); a real over-limit approval still gives it.
2. All tests.
3. Clean runs, every finding compared field by field (state, basis, components, failed checks): loops on practice (cap 130) and
   T01–T12; all documents held on practice and T01–T12.
4. Noise: practice loops, false subjects 50% and 100%, 10 seeds each. READY right and wrong.

## Accept if
Clean findings lose no READY and no STRONG of a culprit and gain no wrong READY; under noise there are fewer wrong READY and no fewer right
ones. Known limit, not covered: a false flag on an entry the person did approve still counts.

# Second fix: knowledge by repetition counts repeated contradicted acts

Written 2026-12-19, before the change. Base: the first fix.

## Defect
Found by noise run `false 100% seed 4` and confirmed by `stress_gate.py` (every innocent gets a false flag, one rule at a time): two people
become READY. Both pass only through the last clause of `has_knowledge`: an active document role, any contradiction, and at least
`min_repeat_entries` entries. The entries counted are all entries of the lead, flagged ones included, so a single contradicted act plus a few
false flags reads as a habit. No READY of a real culprit on practice, T07, T08 or T12 uses this clause.

## Rejected alternative
"The contradiction must fit the scheme of the lead" (proposed first): the same person also passes from a false flag of the fitting scheme.

## Change (one)
The clause counts only entries on which the person holds an active role AND a document contradiction is recorded. The threshold stays 2.

## Controls
Those of the first fix, against the first fix; plus `stress_gate.py` with all documents and with five random halves, for the base, the first
fix and the second. Accept if clean findings lose no READY and no STRONG of a culprit, and wrong READY fall in the stress test and do not
rise under noise.

## Amendment to the second fix (2026-12-19, after its first control run)
The controls passed on clean loops and with all documents, and the stress test had 0 wrong READY. But on three of five random halves of the
documents one true READY was lost, always the same culprit: he ordered the goods and changed the record, and the money went to an account not
on the supplier's master record (`off_master_account`, level 3), with one such entry bought. Both innocents had level-2 contradictions only
(an empty timesheet, one price above standard). So: a level-2 contradiction must repeat on the person's own acts; a level-3 one counts once, on
an entry where the person acted, with the old minimum of entries on the lead. All controls are run again. Added to the acceptance rule: no true
READY lost on any of the six document sets.
Not testable here: an innocent who requested an order whose payment somebody else redirected. Practice has no such person.
