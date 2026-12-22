# Protocol of the blind run (written before the run, 2026-12-02)

Companies: 12 synthetic ones (T01–T12) made by a teammate's generator, used unchanged. The documents of every company are held in full; buying any entry returns its real packet. They are read by
the parser of `test`, without models.

Versions compared:
- **A**: the hackathon version, `test` (queues in front of TOPSIS);
- **B**: the new ranking with the similarity axis off;
- **C**: the same with the similarity axis at 10% (its library comes from the practice case only).

Settings: `config/final.toml` of each version, not adjusted to the companies. `batch = 5`, the unit limit is the company's budget from the generator.
A company that one version cannot read is marked and left out for all three.

Metrics (a culprit is "reached" once at least one entry of their scheme is bought):
1. Culprits reached after 5, 10, 15 and 25 units, summed over the companies.
2. Units until the first culprit of a company (budget + 1 if none).
3. READY, right and wrong (safety check).

"C is better than A" needs all of these:
- the sum of C is at least that of A at every cut-off and strictly larger at two or more;
- by metric 2, C wins against A more often than it loses;
- C has no more wrong READY than A.

If one fails, the design does not count as proven. No setting changes after the run.

## Amendment 1 (before the first result)
A trial start on T01 and T02 stopped in all three versions: the memo patterns for `General` in `final.toml` do not read 22–26% of the synthetic lines (threshold 95%). No ranking
result existed yet. The threshold is lowered to 0.3, **the same** for A, B and C; the patterns stay.

# Run 2 (written before the run, 2026-12-02)

Only the input formats changed since run 1:
- `normalize.py` brings the files to the form of the practice case **before** the versions see them: delimiter `;` to `,`, decimal comma, synonyms of headers, dates `dd.mm.yyyy` to
  `mm/dd/yyyy`, staff and supplier registers recognised by their own `Record,…` line. Amounts, people and entries do not change. All three versions read the same output.
- Only reading was tried (S0–S1, no ranking): C reads all 12 companies, A also reads the 5 that were unreadable.
- **Disclosure:** the results of 7 companies are known from run 1; only T03, T06, T08, T09 and T11 are still blind. In run 1 the dates of T10 with a day up to 12 were read with day and month
  swapped. T10 is read correctly now and its result may change.

Versions, settings, `batch = 5`, budgets, the reading threshold 0.3 and `stop_floor = 0.10` are those of run 1. The practice case takes no part.

Metrics as in run 1, and:
4. **Equal budget curve:** culprits reached by 1, 2, 3, 5, 10, 15 and 25 units per company, the same allowance for every version at each cut-off.
5. **Price of a find:** units per culprit reached.
6. **Controls of the similarity axis** (C only): number of accepted look-alikes per company. The 11 companies without ghosts on the payroll are negative controls and should have 0. T10 has ghosts of another
   kind (leavers kept on the payroll), not written with the network in mind: their place in the ranking is shown, acceptance is neither expected nor required.

"C is better than A" as in run 1, over all companies read and separately over the 5 blind ones.
