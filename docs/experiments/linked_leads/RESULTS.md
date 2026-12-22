# A link in the graph opens a lead: results (2026-12-22)

Protocol: `PROTOCOL.md`, written before the code. Code: `auditclue/linked_leads.py`, switch `[read] linked_leads`, **off** in both configs.
It is the first part of the pipeline that reads the graph: links from the path patterns, entries from the money edges.

| | off | on | placebo (5 draws) |
|---|---|---|---|
| T01–T12, all documents: culprits READY + STRONG / innocents | 3 + 5 / 0 | 3 + 5 / 0; 6 leads opened | no culprit more; one innocent STRONG in one draw |
| T09 proven through the company the rent went to | no (another company of the spouse) | **yes, STRONG** | 0 of 5 |
| T01–T12, loops | 3 + 4 / 0 innocents / 94 units | the same; **0 leads opened** | |
| practice, all documents | 6 READY, 3 innocents STRONG | the same; 5 leads opened | |
| practice, loop, stop 0 / computed stop | 5 READY at 130 units / 4 at 40 | the same, the same units for every find | |
| practice, loops with 50% false subjects, 5 seeds | 5 READY each, 0 wrong | the same | |
| gate stress test, 6 document sets: wrong READY | 0 | 0 | |
| ... innocents STRONG under some false rule, all documents | 9 | **20** | |

## Decision: off
- Condition 1 is met: with all documents T09 is reached through the company of the scheme, and the placebo never does it.
- Condition 3 is met: no culprit lost, no unit more.
- Condition 2 is not met on a strict reading: no innocent is READY anywhere and none is newly STRONG in ordinary runs, but in the stress test 11
  more are. A lead on somebody's pay brings in everybody who approved that pay; when all approvers also get a false control flag, the
  gate takes the pair for a breach. The protocol did not say whether the stress test counts, so it is counted.
- And in the real game nothing changes, because no lead is opened there.

## What it showed
1. **The links are real, the search does not buy the papers that show them.** They appear only once the payee's register extract or the
   employee's file is held, and those arrive with entries no rule points at. On T09 and T10 the loop stops after 6 and 9 units.
2. **A defect of the gate, found on T10, not fixed here** (fixed the same day: `../account_holder/RESULTS.md`; with it the clerk is STRONG). The leads on the leavers open, and the clerk has all three components
   (contradiction, benefit, knowledge), but is held back by false counter-evidence: "their pay goes to an account held by the leaver". The
   bank's own record names one holder, the clerk. `s7_verify.py` also takes as holders the people in `bank_change_history`, that is, those
   whose pay was redirected to the account, so culprit and victims look alike and block each other.

T01–T12 are not a blind test. The Final has no documents, so the change does nothing there. Tests: 240, two of them new, all passing with one test file per process.
A test process, mostly one with several files, sometimes aborts when the embedded database is opened (`ingest.open_db`). It is not this change: the version before it
(`6099f5d`) aborted in 1 of 3 runs of the same files at the same line. The cause is not known; opening chDB alone 150 times never aborts.
