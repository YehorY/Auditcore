# Protocol: a second path through the gate, for frauds on the reported result

Written 2026-12-20, before the code. Base `6403cc1`.

## What is common to all the schemes
An entry states that something happened (goods came, a person worked, an asset was built, stock was counted). A fraud is an entry whose event has no
independent trace, or a contrary one; somebody made it happen; it served them; and it was not a slip. Only the third link differs: money to an own
account (the existing path) or a result that meets a target (this path).

## Change
- **S2, one rule `result_lifted_by_journal`:** a journal outside the document-driven sources that debits balance-sheet accounts and credits profit-and-loss
  accounts, touches no cash, and is not the reversal of an earlier entry of the same amount and accounts. Subject: the approver. Look taken before
  writing this: Final 58 journals of 460,795 entries (no inventory ones yet), T01 3 of 3 scheme entries, practice 0.
- **S6/S7 facts, from documents already parsed:** `unsupported_journal` (the packet of such an entry has a voucher and none of the supporting kinds);
  `count_changed` (a counted quantity changed by somebody who is not the counter).
- **S7 path:** contradiction (one of the two facts) + own act (changed the count; or was the first to name the amount in writing before posting; or
  prepared and approved the entry, or used the override route) + motive (an own target met by a narrow margin, at most 5%) or the same act on two entries.
- **It never gives READY.** The best state is STRONG_CANDIDATE: no money reached the person, so a human decides. Its facts stay out of the existing
  contradiction list and cannot help the first path.
- Whoever only approved in the ordinary chain, or posted on a written instruction, has no own act here.

## Sets
Built while looking at the documents of T01 and T05 only. Held out: T03 and T11 (same family). I have seen their short descriptions and part of the generator's
case list, not their documents. T02, T04, T06 are other families: no change expected. Innocents: all of practice and T01–T12. Final: search only, no documents.

## Accept if
1. every READY, right or wrong, is unchanged on practice and T01–T12 (loops and all documents) and in the gate stress test, which now includes the new rule;
2. no innocent of practice or T01–T12 becomes STRONG through the new path with all documents held;
3. the culprits of T01 and T05 reach STRONG with all documents; the held-out T03 and T11 are reported whatever they show;
4. on the Final the plan reaches no fewer people than now (11 of 19 mapped), and the new leads are counted.
