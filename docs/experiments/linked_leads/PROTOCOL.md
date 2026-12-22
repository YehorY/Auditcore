# Protocol: a link in the graph opens a lead

Written 2026-12-22, before the code. Base: `6099f5d`.

Why: the edge table was built and checked, but nothing reads it, so the normalisation has bought nothing yet. Exploratory look, already made: in
the two schemes no rule sees (T09 rent to the spouse's company, T10 wages of leavers paid into a clerk's account) the link between the
culprit and the money is in the graph when all documents are held, but no lead exists on that landlord or those leavers, so the
gate never looks. T01–T12 are therefore not a blind test of this change.

## Change (one)
After the documents are read (S6), every link path of `patterns.INTEREST` that ends at somebody the company pays opens a lead on them, if
they have none:
- links and entries are read from `edges` and `nodes` only (the first reader of the graph in the pipeline);
- a company: the entries with an edge to it; an employee (pay going to an account another person holds): the entries that pay them;
- the lead is an ordinary one: rule `linked_payee`, scheme `hidden_interest`, level 2 (an interest in somebody the company pays is a
  matter for the disclosures register), source `document`. S3 groups it, a declared interest clears it as for any lead, S4 ranks it with
  the others: no new axis, weight, tier or gate;
- **the link cannot prove itself.** Its source is the documents, the same source as the link evidence, and READY needs two sources. So a
  lead opened only by a link stops at STRONG_CANDIDATE unless the books or a register add something of their own.

Switch: `[read] linked_leads`.

## Arms and sets
Off and on, everything else equal.
1. All documents held: T01–T12 and practice. **Placebo** (5 draws, where links open leads): as many leads on random paid parties and
   employees without a lead, same rule, level and entries. It shows whether the links matter or only the extra leads.
2. Loops from zero documents: T01–T12 (config of the Final), practice (stop 0 at 130 units; computed stop).
3. Practice loops with 50% false subjects, 5 seeds, stop 0.
4. Gate stress test (every innocent falsely flagged, one rule at a time), 6 document sets.
The Final has no documents, so the change does nothing there.

## Keep it on if all hold
- with all documents held at least one culprit more is READY or STRONG, or T09 is reached through the company of the scheme; and the
  placebo does so in at most 1 of its 5 draws;
- no innocent READY anywhere, no innocent newly STRONG on T01–T12 (35 of them were placed next to the schemes), at most one on practice;
- no culprit lost in any loop, and the loops cost at most 10% more units in total.

If it helps with all documents but not in the loops, that is reported as such: the links are real, but the search does not buy the papers
that show them.
