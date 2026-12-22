# Protocol: the head of the company has no manager

Written 2026-12-22, before the fix. Base: `47e100c` plus `two_roles` (not committed). Found in `../two_roles/RESULTS.md`, part 4.

**Defect.** A personnel file that names no manager counts as a contradiction (a sign of a ghost employee). The chief executive has none either: in every company looked at
they are the only one without a manager, in the file and in the staff directory. When a lead opened on their pay, the gate made them STRONG in 11 of 12 companies.

**Change (one), `s7_verify.py`.** A missing manager is no contradiction for somebody who is themselves a manager: at least one person in the staff directory reports to them. A ghost
has nobody. No titles and no list of positions.

**Accept if all hold**
- the config (T01–T12 and practice, all documents and loops): every finding identical, since no such lead opens there;
- the runs of `two_roles` part 4 that showed the defect (L3, new leads and whole budget): no chief executive STRONG, no culprit lost, no new innocent;
- stress test, 6 document sets: no wrong READY, no more innocents STRONG than before;
- a test: a person with no manager and no reports still gives the contradiction.
