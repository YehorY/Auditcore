"""Suspicion spreads along instructions that were carried out without a question, and nowhere else."""

import pytest

from auditclue.accomplices import spread

BOSS, MANAGER, CLERK, OTHER = "p-1", "p-2", "p-3", "p-4"


def msg(sender, to, at, body="Post it today.", entry="E1"):
    return {"entry": entry, "sender": sender, "to": to, "at": at, "body": body}


def who(messages, preparers, entries=("E1",), proven=()):
    return {p: m["from"] for p, m in spread(BOSS, set(entries), messages, {e: set(v) for e, v in preparers.items()}, frozenset(proven)).items()}


def test_the_one_who_posted_without_a_question_is_marked():
    assert who([msg(BOSS, CLERK, "1")], {"E1": [CLERK]}) == {CLERK: BOSS}


def test_a_question_to_the_sender_clears():
    assert who([msg(BOSS, CLERK, "1"), msg(CLERK, BOSS, "2", "Is there an invoice behind this?")], {"E1": [CLERK]}) == {}


def test_the_chain_goes_through_the_one_who_passed_it_on():
    """Boss -> manager -> clerk. The manager relays; the clerk posts but asks the manager."""
    chain = [msg(BOSS, MANAGER, "1"), msg(MANAGER, CLERK, "2")]
    assert who(chain, {"E1": [CLERK]}) == {MANAGER: BOSS, CLERK: MANAGER}
    assert who([*chain, msg(CLERK, MANAGER, "3", "I cannot find the asset. Is there one?")], {"E1": [CLERK]}) == {MANAGER: BOSS}


@pytest.mark.parametrize(("messages", "preparers"), [
    ([], {"E1": [CLERK]}),                                                        # shares the entry, was never told anything
    ([msg(BOSS, CLERK, "1")], {"E1": [OTHER]}),                                   # was told and did nothing
    ([msg(BOSS, CLERK, "1"), msg(CLERK, BOSS, "2", "Noted.")], {"E1": [OTHER]}),  # only answered the sender
    ([msg(CLERK, BOSS, "1")], {"E1": [CLERK]}),                                   # wrote to the culprit, not the other way round
    ([msg(BOSS, CLERK, "1", entry="E2")], {"E1": [CLERK], "E2": [CLERK]}),        # the instruction was about another entry
])
def test_being_near_the_culprit_is_not_enough(messages, preparers):
    assert who(messages, preparers) == {}


def test_a_proven_person_is_not_an_accomplice_as_well():
    assert who([msg(BOSS, CLERK, "1")], {"E1": [CLERK]}, proven=(BOSS, CLERK)) == {}


def test_two_people_writing_to_each_other_do_not_loop():
    both = [msg(BOSS, MANAGER, "1"), msg(MANAGER, CLERK, "2"), msg(CLERK, MANAGER, "3", "Done."), msg(CLERK, OTHER, "4"), msg(OTHER, CLERK, "5")]
    assert who(both, {"E1": [CLERK, OTHER]}) == {MANAGER: BOSS, CLERK: MANAGER, OTHER: CLERK}

