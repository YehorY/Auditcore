# Auditcore

Auditcore is a deterministic search and verification pipeline for fraud audits in which every request for supporting documents is paid. It reads a company's
general ledger and registers, decides which documents to request, and checks which employees the documents prove to be involved. Search and proof are strictly
separated: noisy signals only control the order of purchases, and a person is named by an isolated gate that relies on documents. The project was started at the Audit Clue
hackathon (Cortea, November 2026) and developed further after it.

```mermaid
flowchart TB
    subgraph free["Free search"]
        direction LR
        A["S0–S1<br/>load and normalise"] --> B["S2–S3<br/>rules open leads"]
    end
    subgraph loop["Paid loop"]
        direction LR
        C["S4<br/>rank the leads"] --> D["S5<br/>request documents"]
    end
    subgraph proof["Proof"]
        direction LR
        E["S6<br/>read"] --> F["S7<br/>verify each person"] --> G["S8<br/>sent by a human"]
    end
    free -- "leads" --> loop
    loop <-- "documents go down, what they confirmed goes back to the ranking" --> proof
```

The rules mark suspicious transactions and group them into leads, one per supplier or employee. The highest leads get their documents, and the result of reading them changes the
ranking of the rest. The loop ends when the budget is spent or no remaining lead is worth a request.

## Contents

- [Example of a case](#example-of-a-case): how a buyer was found through a supplier
- [Results](#results): culprits found, innocent people affected, requests spent
- [Selection criteria](#selection-criteria): what decides which leads are checked and who is reported, [formulas](#formulas), [types of fraud](#types-of-fraud)
- [Noise resistance](#noise-resistance): what happens when suspicions are false or a criterion fails
- [Protection against wrong accusations](#protection-against-wrong-accusations): conditions of proof and the role of the language model
- [Data and payment safety](#data-and-payment-safety): lost rows, lost connections, repeated requests
- [Experiments](#experiments): what was tried, including ideas that did not work
- [Limitations](#limitations): what the results do not show and which schemes are missed
- [Code and running](#code-and-running): modules, commands, tests

## Example of a case

A synthetic company with 846 entries, 15 leads. The first lead was a supplier that had billed the same amounts twice and was paid faster than usual. The second was a
supervisor who had approved those payments above their limit.

The documents showed that the goods had been ordered by a buyer who was not mentioned in any of the supplier's transactions. A register extract listed a member of the buyer's
household as a co-owner of the supplier, and the interest had not been declared. The buyer was reported after 7 document requests. The supervisor and the two clerks who
had entered the invoices were not: nothing in the documents showed that they had benefited or known about it, and the report states this for each of them.

## Results

| Data | Main culprits found | Innocent people: proven / strong candidates | Document requests |
|---|---|---|---|
| Organisers' practice case, 350 employees | 5 of 6, all proven | 0 / 4 | 130 |
| 12 synthetic companies, 23 employees each | 7 of 12: 3 proven, 4 strong candidates | 0 / 0 | 94 in total |

*Proven* (`READY_FOR_REVIEW`): every condition is met. *Strong candidate* (`STRONG_CANDIDATE`): a contradiction and a benefit or motive are shown, but knowledge or a second type of source is missing, or
the fraud only improves reported results. A human has to decide. The synthetic companies also contain 5 accomplices, see [Order of review](#order-of-review).

The data of these cases belongs to the organisers or was made for the tests and is not in this repository.

With all available documents at once: 6 of 6 and 8 of 12. This is the most the current rules and gate can reach without a budget limit.

### Saving requests

| Decision | Data | Without it | With it |
|---|---|---|---|
| Ranking the leads instead of taking them in random order | Final case of the hackathon, ledger only | about 4 of 20 culprits reached by 177 requests | 12 of 20 |
| Stopping when further requests are not worth it | 12 synthetic companies | 7 culprits, 175 requests | the same 7 culprits, 94 requests |
| Stopping when further requests are not worth it | Practice case | 5 culprits, 130 requests | 4 culprits, 40 requests |

The calculated stop is on for the synthetic companies and the final case. It is off for the practice case, where it loses a culprit.

## Selection criteria

| Criterion | What it means and how it works | Weight |
|---|---|---|
| **Which leads to check** | | |
| Strength of evidence | Points from 18 rules: 1 for something unusual, 3 for a broken control, 9 for a sign of intent | 36% |
| Amount | Total of the suspicious transactions, on a logarithmic scale | 24% |
| Repetition | Number of suspicious transactions, on a logarithmic scale | 21% |
| Connections | Number of other leads that share transactions with this one | 19% |
| Similarity | Likeness to confirmed ghost employees, found by a small Siamese network. Used only when there is a match | 10%, taken from the four above |
| Reliability | Share of leads of this type that the documents confirmed | multiplies the score by 0.35–1.35 |
| **Is the person involved** | | |
| Contradiction | A document disagrees with the records, for example the money went to an unknown account | required |
| Benefit or motive | The person or their household is connected with the payee, or the person ordered or approved the transaction in breach of controls | required |
| Knowledge | The person acted themselves, wrote about it, or repeated the violation | required |
| Independent sources | At least two of: documents, ledger, registers | required |
| No innocent explanation | No valid delegation, declared interest or repayment | required |
| **Whom to review first** | | |
| Clarity of role | Distance between the person's places as an organiser and as a helper | 20% |
| Evidence, amount, share and strength of the lead | How much the documents show about the person and how closely they are tied to the lead | 20% each |

A rule is one function with its settings, and a rule whose data is missing in a company switches itself off. In a [test](docs/experiments/stacking/RESULTS.md) with 10 extra artificial rules, useful ones improved the
search by 12% and useless ones reduced it by 5%.

All leads compete in one ranking, and it is recalculated after every round of documents. A type of fraud that documents keep confirming moves up, one that they do not confirm moves
down. The scheme comes from an earlier project on locating a drone without GPS, where many noisy signals also decide where to take the next expensive measurement.

### Formulas

Leads and people are ranked with TOPSIS combined with a weighted product. Criterion $j$ of alternative $i$ is first scaled to 0..1 between fixed reference points $L_j$ and
$U_j$, and the weights $w_j$ add up to 1:

$$z_{ij} = \mathrm{clip}\left(\frac{x_{ij} - L_j}{U_j - L_j},\ 0,\ 1\right)$$

TOPSIS measures how close an alternative is to the best possible one and how far from the worst:

$$T_i = \frac{d_i^-}{d_i^+ + d_i^-}, \qquad d_i^+ = \sqrt{\sum_j w_j^2 (1 - z_{ij})^2}, \qquad d_i^- = \sqrt{\sum_j w_j^2 z_{ij}^2}$$

The weighted product lowers alternatives that are strong in one criterion only:

$$P_i = \prod_j (z_{ij} + 0.05)^{w_j} - 0.05$$

The final score of a lead includes its reliability $R_i$:

$$S_i = \sqrt{T_i \cdot P_i} \cdot \frac{R_i}{1.35}$$

**Points of a lead.** Within a level the $k$-th rule, counting from zero, adds less than the one before, so any number of signs of one level stays below one sign of the next:

$$\mathrm{points} = \sum_{\mathrm{level}} \sum_{k=0}^{n-1} b \cdot 0.83^{k(k+1)/2}$$

where $b$ is 1, 3 or 9 and $n$ is the number of rules of that level.

**Stopping point.** A lead gets a request only if its score is above

$$\frac{\mathrm{spent}}{\mathrm{budget}} \cdot \frac{\mathrm{unconfirmed\ leads}}{\mathrm{checked\ leads}} \cdot \mathrm{mean}(S / R)$$

The last factor is the average score of the checked leads without their reliability. The threshold is zero at the start and rises when money is spent without results.

### Types of fraud

| Type | Who is usually behind it | Signs in the ledger |
|---|---|---|
| Ghost employees | Payroll and HR staff | Salary after the final settlement, new employee with a fixed salary above the norm, new employee without a settlement |
| Fake suppliers and hidden interests | Buyers, managers | Payee not in any register, payment without an invoice, payment to an employee as an outside party |
| Duplicate payments | Buyers, accounts payable | Two invoices for the same amount from one supplier |
| Bypassing approval | Managers, approvers | Purchases split below the limit, approval above the limit, approval of one's own entries |
| Kickbacks | Buyers, operations managers | Payment much faster than usual, payment outside the payment days |
| Expense claims | Any employee | Claims just below the limit for a second approval, repeated amounts |
| Manipulated results | Directors, finance managers | Sales credited back after year end, sales without shipment, repairs recorded as assets, entries that raise profit without cash |

The rules were developed mainly for fraud in which money reaches the person or their household.

### Order of review

The report also ranks everybody connected with the leads, to show an auditor whom to look at first. Each person gets a place in two separate TOPSIS tables: as an organiser (benefit, initiative, broken
controls, personal target) and as a helper (acted on instruction, asked no questions, instructed by a possible organiser, did not approve). The further apart the two places, the clearer the
role. The order does not change anybody's status.

In the synthetic companies 8 of the 12 main culprits and 3 of the 5 accomplices stand above every innocent colleague. In the practice case only 2 of the 6 culprits do. Accomplices are never accused: the
documents show no benefit of their own. Those who carried out a reported culprit's written instructions are listed separately as people to interview. This list contains 3 of the 5 accomplices and one innocent
employee of the practice case.

## Noise resistance

The ranking combines several criteria so that an error in one of them does not decide the result. The tests below compare how much of the result on clean data is left when the input is
damaged.

| Disturbance | This ranking | Compared with |
|---|---|---|
| 50% more false suspects | 85% | 65% for a version with separate queues for the strongest rules |
| 30% of the marks lost | 100% | 99% for the same version |
| Points or amount fail (missing or no values, garbage, outliers, wrong units), on average | 84% | 78% for a simple formula, points × log(amount) |
| The worst of these failures | 52% | 33% for the formula |

- **Weak spot.** If the amount, the repetition or the connections fail completely, about 6% of the result is lost at most. The points from the rules matter more: losing them costs up to 48%.
- **New criteria.** Three useful artificial criteria improved this ranking by 48% and the formula by 34%. Three useless ones reduced it by 5% and the formula by 8%.
- **Stable order.** Classic TOPSIS reorders the remaining leads when checked ones are removed: 440 pairwise reversals after removing 15 leads of the practice case. The reference points
  are therefore fixed in the first round, which removes the effect.

On clean data this ranking and the formula are level: 12 and 11 of 20 culprits. The tests used the ledger of the final case with artificial errors
([failures and new criteria](docs/experiments/ranking/RESULTS.md), [false suspects](docs/experiments/noise/RESULTS.md)).

## Protection against wrong accusations

No score can make a person guilty. Every [condition of proof](#selection-criteria) has to be met separately, and any innocent explanation blocks the accusation. Connections are also searched
through household members: shared accounts, addresses and company registers.

Documents are read by parsers. A language model reads only the correspondence. Its quotes must match the text word for word, they carry no points and can never serve as the contradiction. A
letter counts only for or against its author.

In a [stress test](docs/experiments/noise/RESULTS_GATE.md) on the practice case the rules, one at a time, falsely marked every innocent employee they could. No innocent employee was reported as proven,
but the number of innocent [strong candidates](docs/experiments/no_manager/RESULTS.md) rose from 1–3 to 5–9. The test used all available documents and five random halves of them, not the 130 requested
in [Results](#results), so its starting number differs from the 4 given there.

An accusation cannot be withdrawn, so it is sent only by hand. If the answer is lost, the program first checks the server's list before it allows another attempt.

## Data and payment safety

**Ledger.** It has no column for the counterparty. Suppliers, invoice numbers and employee numbers appear only in the free text of an entry and are extracted with 27 patterns. The run stops if a
row is lost, if fewer than 95% of the entries of any journal are recognised, or if the settings contradict the company's own policy documents.

**Graph.** The data is kept in chDB (embedded ClickHouse) and mirrored in a graph of people, companies, accounts, documents and entries. A hidden link between an employee and a payee is a short
path in this graph, for example through a shared account or a household member. Searching for these paths finds exactly the links that the reading stage finds with its own code. The
rules give identical results on tables rebuilt from the graph on all 14 datasets, so nothing is lost in it. For now the rules and the gate still read the tables; the graph is the
tested basis for describing new schemes as paths instead of new code ([details](docs/experiments/edge_model/PROTOCOL.md)).

**Requests.** An idempotency key is written to disk before each request is sent. After a lost connection or a crash the request is repeated with the same key and is not charged as a new one.

## Experiments

The plan of each experiment was written before the run. All reports are in [docs/experiments](docs/experiments/README.md). The only exception is the comparison of the ranking with the formula on clean data. The first two ideas below did no better than their
placebo, so neither is used as evidence.

| Question | Result |
|---|---|
| Do networks of suspicious transactions reveal the people involved? | [No](docs/experiments/network_roles/RESULTS.md): AUC 0.65, and 0.65 on random transactions |
| Is following instructions without questions a sign of guilt? | [No](docs/experiments/accomplices/RESULTS.md): 50% do so after a culprit's message, 49% after anyone else's |
| Does the distance between two role tables improve the order of review? | [Yes, slightly](docs/experiments/two_roles/RESULTS.md): 11 of 17 people involved stand above every innocent colleague, against 9 without it. The AUC gain of 0.028 missed the threshold of 0.03 set in advance, so the order is for information only |
| Do five roles, a neural network or additional leads improve it further? | [Not reliably](docs/experiments/two_roles/RESULTS.md): the network was better on unseen synthetic companies but worse on the practice case |
| Can links found in documents open new leads? | [Only with all documents available](docs/experiments/linked_leads/RESULTS.md), so this is switched off |
| Do other ranking weights change who is proven? | [No](docs/experiments/similarity/RESULTS.md): halving or doubling a weight only changes how soon culprits are found |

## Limitations

- **Not a blind test.** The synthetic companies come from one generator, and most of them were used during development. On 5 companies not seen before, an earlier version reached as many
  culprits as the hackathon version and used almost twice as many requests ([details](docs/experiments/blind/RESULTS.md)).
- **No proof on the final case.** Its documents were not kept, so only the search could be tested on it. The team's official result there (15 found, 2 wrong, 177 requests, 5th place) was achieved with another
  branch.
- **Schemes the gate cannot prove:** early revenue recognition, circular payments and stock theft. Their transactions are marked, but the 3 culprits are missed.
- **Schemes no rule sees:** rent paid to a company of the approver's spouse, and wages of former employees paid into a payroll clerk's account. Both culprits are missed. With all documents the first one is found
  through another company of the same spouse.

## Code and running

### Modules

| Stage | Modules | Output |
|---|---|---|
| S0, S1 | `ingest`, `s0_ingest`, `s1_normalize`, `edges` | Ledger, registers, parties, roles, graph |
| S2, S3 | `s2_rules`, `s3_hypotheses`, `evidence_scale` | Flags, leads, points |
| S4 | `s4_prioritize`, `topsis`, `similarity` | Ranking and request plan |
| S5 | `s5_acquire`, `pbc` | Documents and request log |
| S6 | `s6_read`, `readers`, `gemini` | Fields, roles, letters, links between employees and payees |
| S7 | `s7_verify`, `result_route`, `people`, `accomplices` | Evidence, findings, order of review, draft accusations |
| S8 | `accuse` | Sent accusations and answers |

Tables are saved as Parquet after every stage.

### Running

Requires Python 3.12+, [uv](https://docs.astral.sh/uv/) and Linux, macOS or WSL.

```bash
uv run python -m auditclue.run demo
```

The demo runs all stages on a small invented company from `tests/fixtures/s2` (72 ledger lines, 12 documents) in a few seconds. It needs no keys and sends nothing. The output lists the
people the documents point to:

```text
run 20261222T230800Z-b1d4 ok: 11 leads
  READY_FOR_REVIEW  Bob Controller (p-002): counterparty:known supplier co
  STRONG_CANDIDATE  Gil Ledger (p-003): person:p-004
  STRONG_CANDIDATE  Dana Payee (p-005): counterparty:quick supplier co, counterparty:shadow agency
```

To run your own case, put the ledger in `data/practice/raw/ledger.csv.gz` and the registers in `data/practice/records/`, in the format of the invented company, and adjust `config/practice.toml`:

```bash
uv run python -m auditclue.run pipeline practice   # all stages, no paid requests
uv run python -m auditclue.run replay practice     # simulate buying documents that are already held
```

Requests to a paid document service require `--live` and a token.

There are 246 tests. The embedded database sometimes crashes when many test files share a process, so run them separately:

```bash
for f in tests/test_*.py; do uv run pytest -q "$f"; done
```
