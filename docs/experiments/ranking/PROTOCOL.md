# Protocol: what happens to the ranking when one criterion fails, and when criteria are added

Written 2026-12-22, before the code. `RESULTS.md` compared the methods on clean data only, where TOPSIS x WPM (8.34) and points x log(amount) (8.28) are level. The method
was chosen for two other reasons, not measured so far: one broken criterion should not bring the ranking down, and new criteria should be easy to add.

Data and metric as in `RESULTS.md`: the 2,091 leads of the Final, free data, a plan of 177 units, mean number of culprits (of 20) reached over the plan.

## Methods
TOPSIS x WPM (the program, 4 criteria, no similarity); points x log(amount), 2 criteria; product of all 4 criteria (points, log amount, log flags, log links + 1); weighted sum of the
4 scaled criteria; TOPSIS alone; WPM alone. Weights and bounds of the program wherever a method has them, the bounds fitted on the broken data as the program would do.

## One criterion fails (each of the 4 in turn, 10 seeds)
- **missing:** 0 for a random half of the leads;
- **garbage:** its values shuffled among all leads;
- **spikes:** 100 random leads get 10 times its largest value;
- **units:** 10% of the leads multiplied by 1,000;
- **off:** the same value for everybody (one run, no seeds).

## Criteria are added (10 seeds)
1 and 3 new criteria, 0 or 1 per lead: useless (10% of all leads) or useful (40% of the leads of culprits, 10% of the others). Each gets the mean weight of the four; in the product
formulas it is a factor 1 + x, so that a zero does not erase a lead.

## Reading the result
"One broken criterion does not bring the ranking down" is claimed only if, over the failures of points and amount, which both methods use:
- TOPSIS x WPM reaches on average at least 0.5 more than points x log(amount), and more in at least 8 of 10 seeds;
- its worst failure is not worse than the worst failure of the formula.
The average over the failures of all 4 criteria is reported as well: the formula cannot be hurt through criteria it does not have. "Easy to extend" is claimed only if TOPSIS x WPM
gains from useful criteria at least as much as the formula and loses no more from useless ones. Whatever the outcome, it goes into the README.
