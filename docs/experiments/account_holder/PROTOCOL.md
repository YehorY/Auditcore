# Protocol: who holds the account is what the bank says

Written 2026-12-22, before the code. Base: `6099f5d` plus `linked_leads` (off). Found in `../linked_leads/RESULTS.md`.

## The defect
When one employee's pay goes to an account another employee holds, the gate accuses the holder and clears the one whose pay was taken. It
takes as holders everybody the bank's record (`account_holder`) OR the change history (`bank_change_history`) puts next to the account. But the
change history lists the people whose pay was *redirected to* it. On T10 the bank names one holder, the clerk; the history adds the two
leavers whose wages the clerk took. All three count as holders, the direction is lost, and each gets the counter-evidence of a victim, the
clerk included.

## Change (one), `s7_verify.py`
- The holders of an account are the employees the bank's record names. The change history is used only when the bank's record names no
  employee (on practice one culprit is known only that way).
- When the bank names a holder, a pair of employees neither of whom is that holder is no link at all: both are victims.
Nothing else in the gate changes: components, sources, levels and the rule for couples living together stay.

## Runs
Before / after, with `linked_leads` off (the config) and on: all documents held and loops on T01–T12, all documents and loops (stop 0,
computed stop) on practice, 5 practice loops with 50% false subjects; gate stress test on 6 document sets. "Before" = the runs of
`linked_leads`, same code apart from this change.

## Accept if all hold
- `linked_leads` off: no culprit lost, no innocent added to READY or STRONG in any run; every finding that changes is listed;
- `linked_leads` on, all documents: the clerk of T10 is READY or STRONG and neither leaver is;
- stress test: no wrong READY, no more innocents STRONG than before, on every set.

Expected before the run: with the config as it is (links off) nothing is found that was not found before, because T10 has no lead. The change
corrects a wrong clearance; it does not raise the score by itself.
