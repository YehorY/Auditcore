# Protocol: diminishing returns inside an evidence level instead of a cap

Written 2026-12-19. A coarse first look (the next signal keeps 30 / 50 / 70%) was made before this file: 7.38 / 7.55 / 7.56 against 7.80
on the clean Final plan, and no lead there reaches a cap. This run tests gentle decay, as the user asked.

Now: points = min(2, n1) + min(6, 3 n2) + 9 n3, n = number of different rules of the level that fired on the lead.

- `rules`: no caps; inside each level the k-th rule is worth base x (1 - d)^(k-1). Levels do not affect each other.
- `flags`: the same, but every single firing of a rule of that level counts, not only different rules.
Base values stay 1 / 3 / 9. Decay d = 5, 10, 15, 20, 25, 30, 40%.

Sets: Final static plan of 177 units, clean and with 50% / 100% false subjects (10 seeds each, as in `../noise`); full loops on practice (cap
130) and T01–T12 for d = 10, 20, 30%. Metric and decision rule as in `../similarity/PROTOCOL.md`: adopt only if the Final mean rises by at
least 0.5 and no READY is lost and no wrong one appears. Code is not changed, variants are patched in memory.

## Addition (2026-12-19, after the results above, exploratory)
The user prefers decay as the sturdier design for larger sets. Two questions:
1. Constant decay has no safe limit: at 10% four level-2 rules (10.3) outweigh one level-3 rule (9). `accel`: the k-th rule is worth
   base x (1 - d)^(k(k-1)/2), so the loss itself grows and the sum stays finite.
2. Does decay win when a lead can carry many rules? What-if on the Final: 10 more level-2 rules, each firing on 10% of the innocent leads and
   on 10% (noise), 20% (weak) or 40% (good) of the leads of real schemes. 10 seeds, same metric. These rules are invented; the numbers say how the
   scales behave, not how a real larger rule set would.

# Implementation control (written 2026-12-19, before the change is in the project)
The user chose the accelerating 17% scale for its sturdiness with larger rule sets, knowing it costs 0.03 on today's Final plan. So the +0.5 rule
does not apply; the change must not do harm. Base: the code with both gate fixes.
- The real implementation gives the same Final plan metric as the patched variant (7.77 clean, 6.55 at +50% false subjects).
- Loops and all-documents runs on practice and T01–T12, practice loops under 50% and 100% false subjects (10 seeds each): no READY of a culprit lost,
  no new wrong READY. The gate stress test with all six document sets: the same people READY.
- All tests.
Known difference from the caps: the limit is per level. Levels 1 and 2 together could not pass 8 before; now five level-2 rules with oddities can
pass one level-3 rule (9) in the ranking.
