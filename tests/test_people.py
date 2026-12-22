"""The order in which to look at people (auditclue/people.py): distant places in the two role tables raise a person, close ones do not."""

from auditclue.people import COMMON, HELPER, ORGANISER, order


def person(name, lead="L1", **signs):
    return {"lead": lead, "person": name, **{k: 0.0 for k in (*ORGANISER, *HELPER)}, **{k: 1.0 for k in COMMON}, **signs}


STAFF = [person(f"clerk{i}", executed_only=0.5) for i in range(4)]


def test_both_parts_of_a_scheme_stand_above_ordinary_staff():
    found = order([person("boss", initiated=1.0, target=1.0), person("hand", on_instruction=1.0, silent=1.0, for_organiser=1.0, executed_only=1.0), *STAFF])
    assert {x["person_id"] for x in found[:2]} == {"boss", "hand"}
    role = {x["person_id"]: x["closer_to"] for x in found}
    assert (role["boss"], role["hand"]) == ("organiser", "helper")


def test_somebody_with_signs_of_both_roles_is_not_a_clear_case():
    both = person("both", initiated=1.0, target=1.0, on_instruction=1.0, silent=1.0, for_organiser=1.0, executed_only=1.0)
    clarity = {x["person_id"]: x["clarity"] for x in order([both, person("boss", initiated=1.0), *STAFF])}
    assert clarity["both"] < clarity["boss"]


def test_a_person_is_listed_once_with_their_best_lead_and_nobody_is_dropped():
    found = order([person("a", initiated=0.2), person("a", lead="L2", initiated=1.0, target=1.0), *STAFF])
    assert sorted(x["person_id"] for x in found) == ["a", "clerk0", "clerk1", "clerk2", "clerk3"]
    assert [x["place"] for x in found] == [1, 2, 3, 4, 5]
    assert order([]) == []


def test_equal_people_are_ordered_the_same_way_every_time():
    assert [x["person_id"] for x in order(STAFF)] == [x["person_id"] for x in order(STAFF[::-1])] == ["clerk0", "clerk1", "clerk2", "clerk3"]
