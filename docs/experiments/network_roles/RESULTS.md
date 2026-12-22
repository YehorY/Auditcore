# Networks of anomalies and roles: results (2026-12-21)

Protocol: `PROTOCOL.md` (written first; one amendment before any measurement). Code: `measure.py`; per-case output in `out/` (not
committed). All documents held; placebo = the same measure with the anomalous entries replaced by as many random entries of the same
sources, 20 draws.

## Step 0
Passed, see `PROTOCOL.md` (step 0 result): the gate and the interest-link patterns give the same results on the graph for T01–T12.

## Against the decision rule

| condition | needed | measured | |
|---|---|---|---|
| accomplices in their main culprit's network | ≥ 4 of 5 | 4 of 5 | met |
| ... under the placebo | at most half as often (≤ 2) | 2.25 on average (1–4) | **not met** |
| median size of a network holding a culprit | ≤ 8 | 3 | met |
| AUC of roles, culprits vs the others in their networks | ≥ 0.8 | 0.65 (14 culprits, 19 others) | **not met** |
| ... under the placebo | ≤ 0.6 | 0.65 (0.60–0.70) | **not met** |
| practice: AUC / placebo | | 0.88 / 0.89 | the same |
| placed innocents with a suspicious role | ≤ 3 of 35 | 5 | **not met** |

**Failed. Nothing enters the pipeline.**

## What the numbers say
- **The roles do not come from the anomalies.** With random entries in place of the anomalous ones the roles separate the culprits
  exactly as well (T 0.65 vs 0.65, practice 0.88 vs 0.89). What separates them is the person's ordinary place in the work (who
  approves, who holds which link), not what they did on the suspicious entries.
- **Accomplices share a network with their main culprit half the time anyway** (2.25 of 5 under the placebo; on T12 in all 20
  draws): they work on the same entries every day, so any set of that source's entries joins them.
- **The override sign carries the noise.** All five placed innocents with a suspicious role got it as overriders: the approver of the
  ordinary invoices, the requester of an honest capitalisation, the AP supervisor who overrode a duplicate check on a written
  assurance, a declared shareholder with ordinary purchases, the honest twin of a price rise. A document naming someone in an
  override role is ordinary work as often as it is a sign.
- **Three culprits are in no network** and two are bystanders: their schemes leave no anomalous entry they acted on (T04, T06, T10:
  the same cases the rules miss).
- The "asked before acting" sign worked where it was planted (one placed accountant), but on one person it says nothing.

## What it rules out and what is left
Suspicion spread over a network, and roles read from generic signs, are not more than the company's org chart on these data; this is
the third failure of the same kind (shared entries AUC 0.5, the instruction chain 49% vs 50%). The signs that did carry information
before are personal and need a document (a contradiction, an identifier link). A next attempt would have to measure a sign against its
own placebo first, one sign at a time, before building networks from it.
