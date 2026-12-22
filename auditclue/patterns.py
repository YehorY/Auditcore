"""match: a pattern written as data, compiled to SQL over the graph (docs/experiments/edge_model/PROTOCOL.md, tool 3).

A pattern is a list of steps. A step reads one table of the graph (`edges` or `nodes`), keeps the rows its filter allows (SQL over
the alias `e`), and binds variables to expressions over its row (`e.src`, `e.dst`, `e.document`, `KEY(e.value)` ...). A variable bound
by two steps joins them. `where` is SQL over the variables, written `{A}`, plus `{name:A}`: the matching key of what A names (a person's
name, a party's or a name node's own key). `output` is a dict of column -> SQL over the same. Every step after the first must share a
variable with an earlier one: a pattern is one connected path, never a cross product.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

VAR = re.compile(r"\{(?:(name):)?([A-Za-z_][A-Za-z0-9_]*)\}")


def KEY(x: str) -> str:  # noqa: N802 (reads like the SQL it writes)
    """The matching key of a name: lower case, single spaces, no outer spaces (as S1 `norm`)."""
    return rf"lowerUTF8(trimBoth(replaceRegexpAll({x}, '[[:space:]]+', ' ')))"


def NAMEKEY(x: str) -> str:  # noqa: N802
    """The key of a name as written in a document: a trailing "(supplier-00031)" removed first (as S6 `_name_key`)."""
    return KEY(rf"replaceRegexpAll({x}, '[[:space:]]*\\([^)]*\\)[[:space:]]*$', '')")


@dataclass(frozen=True)
class Step:
    filter: str
    binds: dict
    table: str = "edges"


@dataclass(frozen=True)
class Pattern:
    id: str
    steps: tuple[Step, ...]
    where: tuple[str, ...] = ()
    output: dict = field(default_factory=dict)


def compile_pattern(p: Pattern) -> str:
    bound: dict[str, str] = {}
    joins: list[str] = []
    for i, s in enumerate(p.steps):
        alias = f"e{i}"
        conds = []
        for var, expr in s.binds.items():
            here = re.sub(r"\be\.", f"{alias}.", expr)
            if var in bound:
                conds.append(f"{here} = {bound[var]}")
            else:
                bound[var] = here
        sub = f"(SELECT * FROM {s.table} AS e WHERE {s.filter}) AS {alias}"
        if i == 0:
            joins.append(sub)
        elif not conds:
            raise ValueError(f"pattern {p.id}: step {i} shares no variable with the steps before it")
        else:
            joins.append(f"INNER JOIN {sub} ON {' AND '.join(conds)}")
    used = {v for clause in (*p.where, *p.output.values()) for kind, v in VAR.findall(clause) if kind == "name"}
    person_key = KEY("attrs['name']")
    for v in sorted(used):
        joins.append(f"LEFT ANY JOIN (SELECT id, any({person_key}) AS k FROM nodes WHERE origin = 'persons' GROUP BY id) AS n_{v} "
                     f"ON n_{v}.id = {bound[v]}")

    def sql(text: str) -> str:
        def one(m):
            kind, v = m.group(1), m.group(2)
            if v not in bound:
                raise ValueError(f"pattern {p.id}: unknown variable {v}")
            if kind == "name":
                return f"if(startsWith({bound[v]}, 'person:'), n_{v}.k, replaceRegexpOne({bound[v]}, '^[a-z_]+:', ''))"
            return bound[v]
        return VAR.sub(one, text)

    out = ", ".join(f"{sql(expr)} AS {col}" for col, expr in p.output.items()) or "*"
    where = f" WHERE {' AND '.join(f'({sql(w)})' for w in p.where)}" if p.where else ""
    return f"SELECT {out} FROM {' '.join(joins)}{where}"


# --- interest links (S6 `interest_links`) as patterns -------------------------------------------------------------------------
# Identity edges come from `doc_links`: holder -> identifier; attrs keep the config's label (party: staff, household, payee), the
# kind of document, the link type and the holder's name as written (name_key). A person side is a link labelled staff or household
# that resolved to a person.
def _link(cond: str) -> str:
    return f"e.origin = 'doc_links' AND {cond}"


PERSON_SIDE = _link("e.attrs['party'] IN ('staff', 'household') AND startsWith(e.src, 'person:')")
PAYEE_SIDE = _link("e.attrs['party'] = 'payee'")
OWN_ACCOUNT = _link("e.attrs['kind'] IN ('personnel_file', 'payslip') AND e.attrs['link_type'] = 'account' AND e.attrs['party'] = 'staff'")
HOLDER_ACCOUNT = _link("e.attrs['kind'] = 'account_holder' AND e.attrs['link_type'] = 'account' AND e.attrs['party'] = 'payee'")
# who uses an account: a payee, or a person whose own account it is (personnel file, payslip)
ACCOUNT_USER = f"(({PAYEE_SIDE}) OR ({OWN_ACCOUNT})) AND e.attrs['link_type'] = 'account'"
FIELD = "e.origin = 'doc_fields' AND e.attrs['section'] = {s} AND e.attrs['field'] = {f}"
CONTACT = FIELD.format(s="'Emergency contacts and household'", f="'Contact'") + " AND e.attrs['kind'] = 'personnel_file'"
PERSON_ID = FIELD.format(s="''", f="'Person ID'")
REGISTRY_SECTIONS = "('Shareholders', 'Members', 'Partners', 'Directors and officers', 'Managers and officers')"
REGISTRY_NAME = (f"e.origin = 'doc_fields' AND e.attrs['kind'] = 'registry_extract' AND e.attrs['section'] IN {REGISTRY_SECTIONS} "
                 "AND e.attrs['field'] = 'Name'")
TO_PERSON = "replaceOne({A}, 'person:', '')"
SIDE_BINDS = {"A": "e.src", "I": "e.dst", "LT": "e.attrs['link_type']", "PARTY": "e.attrs['party']"}
SIDE_OUT = {"person": TO_PERSON, "subject_key": "{name:B}", "link_type": "{LT}", "household": "toUInt8({PARTY} = 'household')"}
HOUSEHOLD_ACCOUNT = {"person": TO_PERSON, "subject_key": "{name:B}", "link_type": "'account'", "household": "toUInt8(1)"}

INTEREST = (
    # 1. a person and a payee hold the same account or address
    Pattern("shared_identifier", (Step(PERSON_SIDE, SIDE_BINDS), Step(PAYEE_SIDE, {"B": "e.src", "I": "e.dst"})),
            where=("{name:B} != {name:A}",), output=SIDE_OUT),
    # 2. a person's identifier is another person's own account (personnel file, payslip)
    Pattern("shared_with_staff_account", (Step(PERSON_SIDE, SIDE_BINDS), Step(OWN_ACCOUNT, {"B": "e.src", "I": "e.dst"})),
            where=("{name:B} != {name:A}",), output=SIDE_OUT),
    # 3. household by address: an account's holder lives at the person's address; the account is a payee's
    Pattern("household_by_address", (
        Step(HOLDER_ACCOUNT, {"HK": "e.attrs['name_key']", "ACC": "e.dst", "D": "e.document"}),
        Step(_link("e.attrs['kind'] = 'account_holder' AND e.attrs['link_type'] = 'address' AND e.attrs['party'] = 'staff'"),
             {"D": "e.document", "ADDR": "e.dst"}),
        Step(PERSON_SIDE + " AND e.attrs['party'] = 'staff' AND e.attrs['link_type'] = 'address'", {"A": "e.src", "ADDR": "e.dst"}),
        Step(ACCOUNT_USER, {"B": "e.src", "ACC": "e.dst"})),
        where=("{HK} != {name:A}", "{name:B} != {name:A}"), output=HOUSEHOLD_ACCOUNT),
    # 4. household by contact: a person's personnel file names an account's holder as a household contact
    Pattern("household_by_contact", (
        Step(CONTACT, {"PF": "e.document", "HK": NAMEKEY("e.value")}),
        Step(PERSON_ID, {"PF": "e.document", "A": "concat('person:', e.value)"}),
        Step(HOLDER_ACCOUNT, {"HK": "e.attrs['name_key']", "ACC": "e.dst"}),
        Step(ACCOUNT_USER, {"B": "e.src", "ACC": "e.dst"})),
        where=("{name:A} != ''", "{name:B} != {name:A}"), output=HOUSEHOLD_ACCOUNT),
    # 5. a company register names the person among its owners or officers
    Pattern("registry_role", (
        Step(REGISTRY_NAME, {"RD": "e.document", "AK": NAMEKEY("e.value")}),
        Step(FIELD.format(s="''", f="'Entity'"), {"RD": "e.document", "ENT": NAMEKEY("e.value")}),
        Step("e.origin = 'persons'", {"A": "e.id", "AK": KEY("e.attrs['name']")}, table="nodes")),
        output={"person": TO_PERSON, "subject_key": "{ENT}", "link_type": "'registry'", "household": "toUInt8(0)"}),
    # 6. ... or names one of the person's household contacts
    Pattern("registry_household", (
        Step(REGISTRY_NAME, {"RD": "e.document", "HK": NAMEKEY("e.value")}),
        Step(FIELD.format(s="''", f="'Entity'"), {"RD": "e.document", "ENT": NAMEKEY("e.value")}),
        Step(CONTACT, {"PF": "e.document", "HK": NAMEKEY("e.value")}),
        Step(PERSON_ID, {"PF": "e.document", "A": "concat('person:', e.value)"})),
        where=("{name:A} != ''",),
        output={"person": TO_PERSON, "subject_key": "{ENT}", "link_type": "'registry'", "household": "toUInt8(1)"}),
)


def interest_links_sql() -> str:
    """All interest-link patterns, one row per (pattern, person, subject, link type, household)."""
    parts = [f"SELECT '{p.id}' AS pattern, * FROM ({compile_pattern(p)})" for p in INTEREST]
    return "SELECT DISTINCT * FROM (" + " UNION ALL ".join(parts) + ")"
