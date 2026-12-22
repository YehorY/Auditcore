# Who holds the account is what the bank says: results (2026-12-22)

Protocol: `PROTOCOL.md`, written before the code. Code: `s7_verify.py`, `account_owners`. Test: `tests/test_account_holder.py`; the old gate fails it.

| | before | after |
|---|---|---|
| T10, all documents, `linked_leads` on: the clerk who took the wages | SUSPICION, "cleared" by the victims | **STRONG_CANDIDATE**; on the leads of both leavers all three components are there |
| ... the two leavers | SUSPICION | SUSPICION, and no longer accused of each other |
| every other finding of T01–T12, all documents and loops, `linked_leads` off and on | 1,948 findings | identical, apart from the 9 of T10 |
| practice, all documents, loops, loops with 50% false subjects | | identical |
| gate stress test, 6 document sets, off and on: wrong READY | 0 | 0 |
| ... innocents STRONG under some false rule | 9/6/7/6/5/6 (20 on the first set with `linked_leads` on) | the same people |

**Accepted by the protocol: every condition holds.** The change is in the code for both configs; it has no switch, since the old reading was wrong.

- The clerk stops at STRONG, not READY, for one reason: all evidence comes from documents, and READY needs a second kind of source. No rule sees
  anything odd in the ledger there.
- With the config as it is (`linked_leads` off) nothing more is found, as expected: without a link lead nobody looks at the leavers.
- With `linked_leads` on and every document held, 9 of the 17 culprits of T01–T12 are now READY or STRONG, before 8. In the buying loop still 7: the
  papers that show the link are not bought.

T01–T12 are not a blind test: the defect was found on T10. Practice has the case that keeps the fallback honest, a culprit whom only the change
history names. Tests: 242, all passing with one file per process.
