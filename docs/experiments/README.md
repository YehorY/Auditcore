# Experiments

One folder per question: `PROTOCOL.md` is the plan, written before the run, `RESULTS.md` the outcome. Failed ideas are kept.

The reports name scripts (`measure.py`, `run_noise.py` and others) that are not in this repository: they need the data of the hackathon and of the synthetic companies, which is not published. So the numbers cannot
be recomputed from this repository alone.

Names used in the reports: *practice* is the organisers' training case, *the Final* the case of the competition, *T01–T12* the synthetic companies, *READY* and *STRONG* the states `READY_FOR_REVIEW` and
`STRONG_CANDIDATE`, a *unit* one paid request, *placebo* the same test on random data.

| Folder | Question |
|---|---|
| [ranking](ranking/RESULTS.md) | Is TOPSIS × WPM better than a simple formula, and what happens when a criterion fails? |
| [noise](noise/RESULTS.md) | What do false suspects and lost marks do to the ranking, and [to the gate](noise/RESULTS_GATE.md)? |
| [similarity](similarity/RESULTS.md) | How much weight should the Siamese network have? |
| [stacking](stacking/RESULTS.md) | How should several signs on one lead add up? |
| [dynamic_limits](dynamic_limits/RESULTS.md) | Can the stopping point be computed from the case? |
| [blind](blind/RESULTS.md) | How does the ranking do on companies not seen before? |
| [edge_model](edge_model/PROTOCOL.md) | Does one graph hold everything the rules and the gate need? |
| [linked_leads](linked_leads/RESULTS.md) | Can links in documents open new leads? |
| [branches](branches/RESULTS.md) | Do whole branches of the ledger point to schemes no rule sees? |
| [result_route](result_route/RESULTS.md) | How can fraud on the reported result be shown? |
| [accomplices](accomplices/RESULTS.md) | Does suspicion spread along instructions? |
| [network_roles](network_roles/RESULTS.md) | Do networks of suspicious transactions reveal the people involved? |
| [two_roles](two_roles/RESULTS.md) | Do separate rankings of organisers and helpers put the right people first? |
| [account_holder](account_holder/RESULTS.md), [no_manager](no_manager/RESULTS.md) | Two defects of the gate and their fixes |
