# One edge table for every source (design and protocol of step 1)

Written 2026-12-21, before any code. Base: `6b043c7` plus the uncommitted accomplice follow-up and the branch rules (both off).
Idea: the user's design (source x target x time, compress and unfold). Two measured facts shape it:

- More leads did not help: a lead for every branch, ordered by a branch axis, found 0 more culprits (T01–T12 7 -> 7, Final plan 12 -> 12 of 20;
  `docs/experiments/branches/RESULTS.md`).
- What is missing is proof: with every document held, T02, T04 and T06 are still not proven, because no rule or gate path describes their scheme
  (no benefit, accomplices).

So the edge table is not meant to find more by itself. It is meant to make a new scheme a short declarative pattern instead of new code, and to
let the same tools work on any data that can be written as edges.

## 1. The format

### Nodes
`nodes(id, type, attrs)`, one row per thing:

| type | id | attrs (examples) |
|---|---|---|
| person | `person:p-00123` | name, approval limit, hire and leaving dates, employee number |
| party | `party:<subject_key>` | kind (supplier, customer, payee ...), registered or not |
| account | `account:<code>` | name |
| entry | `entry:<entry_number>` | date, amount, source (journal) |
| document | `document:<id>` | kind |
| identifier | `bank:<key>`, `address:<key>` | the normalised value |

An entry is a node, not an edge. This is the Z axis of the cube: a transaction in time that many things point to. Without it, a payment
would need a hyperedge (preparer, approver, party, two accounts, documents).

### Edges
`edges(src, dst, layer, role, t, amount, value, entry, document, origin)`, one row per fact. Everything has a time `t`.

| layer | edge | role (examples) | built today in |
|---|---|---|---|
| money | entry -> account, account -> entry | debit, credit | `ledger_lines` |
| money | entry -> party | pays, bills, pays_staff | `entry_parties` |
| authority | person -> entry | prepared, approved | `entries`, `person_roles` |
| authority | person -> person | delegated (with its scope and dates in `value`) | registry tables |
| document | document -> entry | supports | `documents` |
| document | document -> entry | states (`role` = field, `value` = what the document says) | `doc_fields` |
| document | person -> document | named_as (requested, accepted, keyed the account ...) | `doc_roles` |
| message | person -> person | wrote (`value` = signal label, `document`, `entry` cited) | `doc_messages`, `message_signals` |
| identity | person -> identifier, party -> identifier | holds_account, lives_at | `doc_links`, registry |
| registry | person -> party | declared_interest | disclosures register |

`origin` names the source table and row, so every edge can be traced back to the file it came from.

Two things are not stored: `interest_links` and the branch profiles. They are derived from the edges: an interest link is the path
person -> identifier <- party, and a branch profile is a measure over the money edges of one node.

## 2. The tools (the only code that reads edges)

| tool | what it does | example |
|---|---|---|
| `measure(node or pair, layer, window)` | an aggregate over the edges of one node or pair: count, total, mean, gaps between dates | branch profile; the sum of a supplier's invoices approved by one person within 7 days |
| `compare(entry, field)` | the value a document states against the value in the ledger or the registry for the same entry | invoice price above the item master; the paid account not on the supplier's master record |
| `match(pattern)` | finds every place where a small path pattern holds; a pattern is a list of edges with shared variables and conditions | person -approved-> entry -pays-> party -holds_account-> bank <-holds_account- person |
| `unfold(match)` | from a match back to the entries and documents it rests on, for citing | the entries a finding cites |
| `spread(node, layer)` | a walk from a proven node along chosen layers, with restart | whom to ask first (the accomplice chain) |

A pattern is data, for example:

```toml
[[pattern]]
id = "benefit_shared_account"
component = "benefit_or_motive"     # which gate component it can close
level = 3
edges = [
  ["P", "approved", "E"],
  ["E", "pays", "X"],
  ["X", "holds_account", "B"],
  ["P", "holds_account", "B"],
]
where = ["X.type = 'party'", "not declared_interest(P, X)"]
```

The gate's requirements do not change: a READY still needs a contradiction, a benefit or motive, and knowledge, from at least two sources, with
no unresolved counter-evidence. What changes is that each of them becomes the result of patterns and comparisons over one table, instead of
code written against several tables.

## 3. Step 1: move the system onto the edge table without changing what it decides

### What is built
1. **1a, the table.** `edges` and `nodes` built after S1 (ledger and registry layers) and after S6 (document, message and identity layers).
   Nothing reads them yet.
2. **1b, the rules.** Each of the 19 S2 rules is rewritten as `measure` / `compare` / `match` over the edges, next to its SQL. One rule at a time.
3. **1c, the gate.** The evidence S7 collects (roles named in documents, document facts, interest links, message signals, counters such as
   delegations and declared interests) is rewritten the same way. The decision code reads the same evidence rows as now.

### How it is checked (all must hold, on every set)
Sets: the test fixtures, practice, T01–T12 (config), the Final copy with S0–S4 done.

- **1a, nothing lost:** every row of the source tables is in `edges` or `nodes` (count per origin table equal), and every edge points to
  existing nodes.
- **1b, the same flags:** for each rule the set of (rule, subject, entry) from the edges equals the set from its SQL, exactly.
- **1c, the same decisions:** the `evidence` table is the same row for row, and `findings` has the same states for the same people,
  in the loop and with all documents held.
- **Time:** S2 and S7 on the Final take at most twice as long as now.

### If something does not fit
A rule or a piece of evidence that cannot be written with the five tools stays in SQL, is listed in the results with the reason, and the next
one is moved. The result of step 1 is then the list of what fits and what does not. That is useful by itself: it shows where the format is
not yet universal.

### What step 1 does not do
It finds nothing new and changes no requirement, weight or limit. The old code is removed only after all three checks have held on every set,
and only with the user's decision.

## 4. After step 1 (each with its own protocol)
- **New schemes as patterns.** For T02, T04 and T06 someone has to say what counts as proof there (fraud without own benefit, accomplices). With
  the edge table that is one pattern and one test, not a new module. Measured as now: more culprits, no wrong READY, no lost culprit.
- **New data.** A new source (another ERP, bank statements) needs only its mapping into edges; rules, gate and patterns are reused.
- **Contagion.** `spread` over the authority and message layers replaces the hand-written instruction chain, which failed its placebo
  (50% vs 49%), so it is measured again against a placebo before it is used.

## Results of step 1a (2026-12-21)
Code: `auditclue/edges.py`, built at the end of S1 (`nodes_books`, `edges_books`) and S6 (`nodes_docs`, `edges_docs`); `nodes` and `edges` are views
over both. S6 fails if a row is lost or a reference the pipeline made points nowhere. Tests: `tests/test_edges.py`; the whole suite passes.

| set | rows lost | references to nothing | tables not mapped | names not resolved to a person or party | time |
|---|---|---|---|---|---|
| practice, S0–S6 (all documents) | 0 | 0 | 0 | doc_links 227, disclosures 7, share register 2 | 14 s for the whole run |
| Final, books only | 0 of 2.0 M edges | 0 | 0 | disclosures 29, share register 2 | 2.5 s for the build |
| T01–T12, books only | 0 | 0 | 0 (after adding `management_targets`, `rent_schedule`) | disclosures 1–2 | about 2 s each |

What the run showed:
- **Not universal yet: names.** 227 of 1,385 identifier links on practice name someone that no register resolves to a person or a party (a
  payee whose name differs from the subject key, a household member). They stay `name:` nodes. Interest links are made from exactly these
  edges, so step 1c has to resolve names the way S6 does today, or reproduce its matches by another route.
- **New registers appear per company.** T01–T12 have two tables practice does not have. An unknown table is reported, never dropped
  silently; mapping one takes a few lines.
- **A source can cite what the case does not hold.** The test fixture's open items cite an entry the ledger does not have. Such a citation is
  kept as an edge and reported as a warning (`cites_missing`); only a reference the pipeline itself made is an error.
- Nothing reads the tables yet; flags and findings are unchanged (the suite and the fixture pipelines give the same results).

Next: 1b, the 19 rules one at a time against their SQL.

## Amendment to step 1b (2026-12-21, before its code)
Reading the 19 rules showed that 1a checked rows, not columns: the payroll month (`ref`, three ghost-payroll rules) and the kind of an internal
entry (`self_approval` tells closing journals from outside payments by it) were not carried, yet their rows counted as "in the graph" or
"no fact". So 1b is done in this order:

1. **Every column is carried.** Each edge and node gets `attrs`, the columns of its source row that have no field of their own. The
   classification of an entry (pattern, kind, invoice, payroll month) is an attribute of the entry node: `entry_parties` is one row per entry.
2. **Projections:** the tables the rules read (`entries`, `ledger_lines`, `entry_parties`, `persons`, `subjects`, `delegations`,
   `opening_items`) are rebuilt in a separate database from `nodes` and `edges` only. Derived columns (a subject's entry count, total, dates)
   are computed from the edges, as a measure.
3. **The same rules on them:** the 19 rules run unchanged on the projections; for each rule the set of (rule, subject, entry) must equal
   the one from the source tables. Any difference is a column or a meaning the graph does not carry, and is fixed in the graph, not in the rule.

Rewriting the text of the rules as patterns is left until it buys something: it changes no flag, and the patterns matter for the gate (1c).

## Results of step 1b (2026-12-21)
Code: `attrs` on every node and edge (`auditclue/edges.py`, `CARRIED` lists the columns that have a field or an edge of their own);
`auditclue/graph_views.py` rebuilds the seven tables the rules read from `nodes` and `edges` alone. Test:
`tests/test_edges.py::test_the_rules_give_the_same_flags_on_tables_rebuilt_from_the_graph`; the whole suite passes (235).

| set | rule flags from the source tables | from the graph | identical | rebuilt tables equal (rows, values, column types) |
|---|---|---|---|---|
| practice | 2,085 | 2,085 | 2,085 | all 7 |
| Final | 11,835 | 11,835 | 11,835 | all 7 |
| T01–T12 | 139–269 each | the same | all | all 7 |

Rebuilding the tables takes 3 s on the Final.

What the first runs caught, each fixed in the graph, never in a rule:
- **Columns lost behind a counted row** (1a counted rows only): the payroll month and the entry's kind; an employee number on an entry that
  also names a party (the employee edge was made only when there was no party).
- **Text in the register's form:** the delegation register writes "Name (p-00123)"; the graph keeps the person, so the name is read
  from the person node.
- **A type, not a value:** amounts rebuilt from edges came back as "maybe empty" (Nullable). On a row with no partner the rule
  `result_lifted_by_journal` then compared with NULL instead of 0, and 5 flags on practice and 3 on T01 were missing although every value
  was equal. The check now compares column types as well as values.

Still not done: the rules read the rebuilt tables with their own SQL, not patterns. The graph is shown to carry what the rules need; the
pattern tools (`match`) are first needed for the gate in 1c.

Next: 1c, the gate's evidence from the graph, row for row; first problem known from 1a: 227 of 1,385 identifier links on practice name
someone no register resolves.

## Protocol of step 1c (2026-12-21, before its code)
The gate (S7, with `result_route`, `accomplices`) reads the document tables of S6, the registers and the results of S2–S5.

**1c-i, the gate on the graph.** In the database `graph`: the S6 tables (`documents`, `doc_fields`, `doc_roles`, `doc_messages`,
`message_signals`, `doc_links`) and the registers the gate reads (`suppliers`, `disclosures`, `item_master`, `management_targets`) are
rebuilt from `nodes` and `edges` alone; `interest_links` is derived from the rebuilt `doc_links` by S6's own code; the results of S2–S5
(`flags`, `hypotheses`, `hypothesis_entries`, `candidates`, `actor_groups`, `unavailable` ...) are copied, since 1b showed the flags equal.
S7 runs unchanged there. Kept if: the rebuilt tables equal the source (rows, values, types), and `evidence` and `findings` equal the
source run row for row (states, people, basis, cited entries), on the fixtures and on practice with all documents held.
T01–T12 and the Final have no documents in the offline copies, so 1c cannot be checked on them.

**1c-ii, the first pattern.** `match` (a pattern as data, compiled to SQL over `edges`) and the interest link written as a pattern:
person -holds-> identifier <-holds- party, with the 2-hop household paths as their own patterns. Compared with S6's `interest_links`:
how many of its links the pattern finds, and which it does not and why (names the graph does not resolve, household paths, register
sections). This is a measurement, not a replacement: S6 keeps building `interest_links` until the pattern finds the same set.

## Results of step 1c (2026-12-21)
Code: `graph_views.project_docs` (the S6 tables and the registers the gate reads, from the graph), `auditclue/patterns.py` (the `match`
tool and the interest links as patterns). Tests in `tests/test_edges.py`; the whole suite passes (238).

**1c-i, the gate on the graph** (practice with all documents held, and the test fixtures):

| | source | graph | equal |
|---|---|---|---|
| rebuilt tables (documents, doc_fields, doc_roles, doc_messages, message_signals, doc_links, registers, interest_links) | | | all, rows, values and types |
| evidence | 349 rows | 349 | all |
| findings | 419 (8 READY, 4 STRONG) | 419 (8 READY, 4 STRONG) | all, every column |

Control first: two gate runs on the source tables are identical. The first graph run differed in 2 findings, only in the order of the
cited documents and so in the reasoning text: the gate lists documents in the order the table stores them, and the rebuilt tables had
no sorting key. They now take the source's key. **The gate depends on storage order** (no explicit sort); harmless while tables are
built the same way, but worth an explicit sort.

**1c-ii, the first patterns.** S6 builds an interest link along five kinds of path; each is a pattern of 2–4 steps over the graph:

| pattern | path | links on practice |
|---|---|---|
| shared_identifier | person -holds-> account/address <-holds- payee | 21 |
| shared_with_staff_account | person -holds-> account <-own account- another person | 5 |
| household_by_address | holder of an account lives at the person's address; the account is a payee's or another person's | 10 |
| household_by_contact | the person's file names the account's holder as household | 5 |
| registry_role / registry_household | a company register names the person (or a household contact) as owner or officer | 3 / 0 |

Result: **30 of 30** S6 links found, none extra, the household mark equal on all; the same on the fixtures. The one miss of the first
version (a household account that was another employee's salary account) was a path the pattern lacked, not a gap in the graph.
Holders are now resolved by name and by person id (payslips name a person by id). Names that resolve to nobody (227 of 1,385 on
practice) did not stop any link: the patterns compare name keys, as S6 does.

Not checked: T01–T12 and the Final. **Correction (same day):** the reason given here was wrong for T01–T12, whose offline copies do hold documents (about 4,000 per company; only the books had been copied). The check is step 0 of `docs/experiments/network_roles/PROTOCOL.md`. The Final holds none. `registry_household` found nothing on practice; it is
covered only by its equality with S6 on the fixtures.

Step 1 is complete: the rules, the gate's evidence and its findings are the same on the graph, and the most complex derived
evidence is written as patterns. S6 still builds `interest_links`; switching it to the patterns, and removing the old code, is the
user's decision.
