# Possible accomplices: suspicion spread along instructions (2026-12-20)

Protocol: `PROTOCOL.md`, written before the code. Code: `auditclue/accomplices.py`, switch `[verify.accomplices] enabled`, **off** in both configs.

| Check of the protocol | Result | Passed |
|---|---|---|
| states of all findings, 26 runs | identical, same units | yes |
| accomplices marked, all documents | 4 of 4 (T01, T03, T11, T12); the 5th (T10) has no proven source | yes |
| the same in the loops | 3 of 4 (T12: the needed packet is not bought) | – |
| innocents marked, 13 companies | 1 (practice: a clerk who keyed vouchers the culprit asked for) | yes |
| **placebo below the real rate** | **receivers who carry it out without a question: proven sources 9 of 18 (50%), everybody else 35 of 72 (49%)** | **no** |

**Verdict: not accepted.** Carrying out a colleague's message without a question is ordinary work. The chain says nothing about guilt; what carries the mark is that the entry itself is already proven.

On the cited entries alone, people reached by a culprit's message: 4 of 4 accomplices marked, 1 of 9 innocents (the others did not act on it or asked). This is the same data the rule was seen on, and the
generator writes honest clerks who ask, so it is no confirmation.

What the mark honestly means: "carried out an entry proven fraudulent, on a written instruction, without a question". That is a list of whom to ask first, not of accomplices.

The purchase priority from the protocol was not built: there is no point in spending units on a sign that does not beat its placebo.

To decide it: cases where the clerk stays silent and is innocent, and where the accomplice does ask.

# Part 2: the mark as a priority for document requests

Option `[prioritize] accomplice_priority` (an outside multiplier). 85 loops, 0 failed. Not kept; the code was removed when part 3 replaced it.

| | off | on | placebo (3 draws; 1 under noise) |
|---|---|---|---|
| T01–T12: culprits / true accomplices marked / units | 7 / 3 / 88 | 7 / 3 / 88 | 7 / 3 / 88 |
| practice, stop 0, cap 130: finds at | 5, 10, 25, 30, 60 | 5, 10, 30, 30, 55 | as off |
| practice, dynamic stop, 40 units: finds at | 5, 10, 25, 30 | 5, 10, 30, 30 | as off |
| practice, +50% false subjects, 5 seeds | 5 finds each | 5 finds each, single finds 5 units earlier or later | as off |

Innocents READY: 0 everywhere. **Verdict by the protocol: not kept on**, it finds nothing more and saves nothing.

Why: suspicion spread over a person's leads follows their job, not the scheme. On practice one marked clerk pushes 70 ordinary supplier leads. On T01 and T12 the marked person has no lead of their own to push;
on T03 and T11 the only such lead is the proven one, which already has a document and is left out of this multiplier. The placebo is weak for the same reason: the random people mostly sit on no lead.

What cannot be shown on these data: with every document held none of the 5 accomplices rises above SUSPICION (T10: no finding), so no request, however aimed, can change a state here. A request that could matter is narrower:
the unbought entries of the SAME proven scheme that the marked person carried out (T01 2, T03 1, T11 3 left), or their personnel file. Its value needs cases where an accomplice gains something.

# Part 3: a narrow follow-up request

`[prioritize] accomplice_followups`, **on in `config/final.toml`**, not set in `practice.toml`. It asks for at most two documents per marked person: one more entry of the same proven lead, and their personnel file. The mark stays
out of the summary unless `[verify.accomplices] enabled` is set. 38 loops, 0 failed.

| | off | on |
|---|---|---|
| T01–T12: culprits / innocents READY or STRONG / units | 7 / 0 / 88 | 7 / 0 / 94 |
| practice, stop 0, cap 130: finds at | 5, 10, 25, 30, 60 | 5, 15, 30, 30, 60 |
| practice, dynamic stop, 40 units: finds at | 5, 10, 25, 30 | 5, 15, 30, 30 |
| practice, +50% false subjects, 5 seeds | 5 finds each, 0 wrong READY | 5 finds each, 0 wrong READY |

**Kept on by the protocol:** nobody lost, no innocent added, two units per marked person (T01, T03, T11: 6 units), one on practice.

What the extra documents showed:
- second entry: all three true accomplices were silent again, and so was the one innocent clerk on practice. Repetition does not separate them either;
- personnel files (T01, T03, T11): no interest of their own.

So the requests go to the right documents, but on these data the answers change no conclusion, as expected before the run. The cost is real: about two units per person, and on practice two finds come 5 units later.
