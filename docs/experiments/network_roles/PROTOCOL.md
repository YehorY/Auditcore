# Protocol: suspicion on the network of anomalies, then the role of each member

Written 2026-12-21, before any code. Base: `6b7347f` (edge table, step 1 of `docs/experiments/edge_model`).

The user's idea: do not hunt for named schemes. Collect signs that hold whatever the scheme is; when one member is suspect, the whole
network falls under suspicion, and then each member's role is worked out, so an innocent member is cleared by its role, not by
being left out.

What we already know, and what this protocol must not repeat:
- spreading suspicion along ordinary links failed: shared entries AUC 0.5 (5 innocents hit), the instruction chain failed its
  placebo (49% of sources vs 50% of ordinary writers). Everyone in a company is linked to everyone through ordinary work.
- so the network here is built only from **anomalous** edges, and suspicion of a network only steers which documents to ask for;
  a verdict stays personal (the gate: contradiction, benefit or motive, knowledge, for each person on their own).

## Step 0: a correction, checked first
The step 1c report said T01–T12 hold no documents offline. Wrong: their offline copies hold about 4,000 per
company; only the books and registers had been copied. Before anything else, 1c-i (the gate on the graph: same evidence and findings)
and 1c-ii (interest links as patterns: same links as S6) are run on T01–T12 with all documents held. If either differs, that is fixed
first and reported; this protocol waits for it.

## Data and truth
- T01–T12 (the teammate's generator): 17 culprits (12 who ran a scheme, 5 accomplices), and **35 innocents placed next to the
  schemes**, each with the reason it is there (the accountant who keyed the transfers on a written instruction and asked for
  support; the approver of the ordinary invoices; the honest twin of the scheme's transaction). Every other person of a company
  (23 each) counts as innocent too.
- practice: 6 culprits, no placed innocents; used for the role measure only.
- the Final has no documents offline: not used.
- Two states for every measure: **free data** (books and registers) and **all documents held**. The second is the ceiling.
- T01–T12 are not a blind test: we have looked at these cases before. The definitions below are fixed now and not tuned afterwards.

## Definitions (fixed before the code; all read from the edge table)
**Anomalous entry** (the set A): an entry flagged by any S2 rule of level 2 or 3, or an entry a held document contradicts (a field
of `CONTRADICTION_FIELDS` on it). Level-1 rules (statistical oddities) do not count.

**Signs of a person** (each a count over A; no scheme named):

| sign | from the graph |
|---|---|
| benefit | the person or their household holds an identifier (account, address, register role) of a party that entries of A pay |
| override | on entries of A: approved their own entry, approved above their own limit or outside a delegation, or is named in a document in an override role (the gate's `ACTIVE_ARRANGEMENT_ROLES`) |
| instruction | wrote a message about an entry of A to someone who then prepared or approved it |
| acted | prepared or approved entries of A |
| asked | wrote back to the sender of such a message with a question (a "?") before acting |
| peer deviation | the person's own branch score among staff (`branches`, step of `docs/experiments/branches`) |

**Network:** persons are joined when both acted on the same entry of A, when one wrote about an entry of A to the other, or when one
has the benefit sign on a party the other's entries of A pay. A network is a connected group. No seed and no answer is used.

**Role** (fixed order, first that holds):
1. beneficiary: benefit > 0
2. instigator: instruction > 0 and (override > 0 or benefit > 0)
3. overrider: override > 0
4. executor who asked: acted > 0 and asked > 0
5. executor: acted > 0
6. bystander: in the network by a message only

Suspicious roles: 1–3.

## Measures (each with a placebo; the placebo replaces A by as many entries drawn at random from the same sources, 20 draws)
**M1, the network catches the scheme, not the company.** For each case, the network that holds the scheme's main culprit:
- accomplices in it (of 5);
- placed innocents in it, and its size against the 23 staff;
- placebo: how often the main culprit and the accomplice share a network when A is random.

**M2, roles separate the guilty from the innocent inside the network.** Over all networks that hold a culprit: suspicious role vs
not, culprits (17) against everyone else in those networks, placed innocents reported apart. AUC of the order
beneficiary > instigator > overrider > executor who asked > executor > bystander. Placebo: the same with random A. On practice the
same, culprits (6) against the others in their networks.

## Decision rule (fixed now)
M1 and M2 count as passed if, with all documents held:
- at least 4 of the 5 accomplices share a network with their main culprit, while under the placebo they do so at most half as often;
- the median network holding a culprit has at most 8 people (a third of the staff);
- AUC of the roles at least 0.8 for culprits against the others in their networks, with the placebo at most 0.6;
- at most 3 of the 35 placed innocents get a suspicious role.

Free data is reported but not judged: most signs need documents.

**Only if both pass**, a third step, with its own protocol: the network as an axis of the TOPSIS ranking of document requests
(a lead in a network with a suspicious role ranks higher). Arms off and on, T01–T12, practice, practice under noise, the gate stress
test; kept only with more culprits found for at most proportionally more units, no wrong READY, no innocent STRONG, no culprit lost.
The gate is not changed by anything in this protocol.

If M1 or M2 fails, the result is reported with which sign or which kind of link carried the noise, and nothing enters the pipeline.

## Amendment before any measurement (2026-12-21)
The order for the AUC put "executor who asked" above "executor". Asking before acting is the innocent's sign, so the order is
beneficiary > instigator > overrider > executor > executor who asked > bystander (scores 5 to 0). The roles themselves and the
suspicious roles (1–3) do not change. Two details fixed with it: "before acting" means the question was sent no later than the entry's
posting date; a party paid by an entry of A includes an employee it pays (an interest link may name a person).

## Step 0 result (2026-12-21)
On T01–T12 with all documents held (3,784–4,164 documents each): the rebuilt tables equal the source everywhere; evidence equal on all
12; interest links from the patterns equal S6's on all 12 (2, 3, 2, 6, 2 links on T07, T08, T09, T10, T12; none on the others);
findings equal on 11. On T03, 4 of 49 findings differ only in the reasoning text: the gate lists the rules of a lead in the order a
GROUP BY returns them (no ORDER BY). Two gate runs on the source tables are identical, so it is storage order, not meaning: states,
basis and cited entries are equal. It is the second place where the gate's text follows storage order (after the order of cited
documents in step 1c); both are left as they are, since this protocol does not change the gate.
