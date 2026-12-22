# Blind run: result (2026-12-02)

Protocol: `PROTOCOL.md`, written before the run; amendment 1 before the first result.

| | A (hackathon version) | B (one ranking) | C (+ similarity) |
|---|---|---|---|
| Companies read | 7 of 12 | 7 | 7 |
| Culprits reached by 5 / 10 / 15 / 25 units (of 10) | 3 / 3 / 3 / 3 | 5 / 5 / 5 / 5 | 5 / 5 / 5 / 5 |
| Units spent | 26 | 43 | 43 |
| Culprits READY | 1 | 1 | 1 |
| Wrong READY | 0 | 0 | 0 |
| First find against A: wins / losses / ties | – | 3 / 0 / 4 | 3 / 0 / 4 |

The rule "C is better than A" is met. But:
- **C equals B in everything:** no look-alike was accepted in any company (none has ghosts of the known kind). The axis did not pass a blind test, because it never switched on.
- **More units were spent:** 43 against 26. Per unit that is 0.116 and 0.115 culprits, the same. Part of the gain comes from A stopping at 3–5 units.
- 3 wins and 0 losses of 7: p = 0.125 (sign test), too little to call it proven.
- Company budgets are 20–25 units, plans 3–7: the search has too few leads (7–14 per company).
- 5 companies were read by no version (other headers, dates, register names).

# Run 2: all 12 companies after `normalize.py` (2026-12-02)

Protocol: `PROTOCOL.md`, section "Run 2", written before the run.

| | A (hackathon version) | B | C (+ similarity) |
|---|---|---|---|
| Companies read | 12 | 12 | 12 |
| Culprits reached by 1 / 2 / 3 / 5 / 10+ units per company (of 17) | 1 / 1 / 5 / 5 / 5 | 1 / 3 / 6 / 7 / 7 | 1 / 3 / 6 / 7 / 7 |
| Units in total | 41 | 73 | 73 |
| Units per culprit reached | 8.2 | 10.4 | 10.4 |
| READY right / wrong | 1 / 0 | 2 / 0 | 2 / 0 |
| First find against A | – | 3 / 0 / 9 (p = 0.125) | 3 / 0 / 9 |

The 5 blind companies alone (T03, T06, T08, T09, T11; 7 culprits): reached 2 = 2 = 2, first find 0 / 0 / 5, units 16 against 30; B and C have one more right READY (T08). The rule "C is better
than A" is **not met** on the blind ones.

Controls of the similarity axis: 0 look-alikes accepted in all 12 companies, the negative controls are clean. T10 (leavers kept on the payroll): the ghosts are 2nd and 6th of 23, none passed the threshold.
There is no positive control with the scheme of the final case, the generator does not make it.

Conclusion: on an equal small budget (2–5 units) one ranking finds more (3 against 1 at 2 units, 7 against 5 at 5), but the whole gain is T02, T04 and T12, already seen in run 1. On the 5 new
companies there is no difference in finds, and almost twice as many units are spent. With everything spent a find costs more (10.4 against 8.2). The similarity axis never switched on. The
design is not proven; the limit is the search, which plans 3–7 units of a budget of 20–25.
