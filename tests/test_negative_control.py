"""Negative control: matching on content merges distinct commitments; IDs do not.

`by_content` is the heuristic SPEC section 4 rule 2 rules out: it keys on
the wording of what was committed (the action), the amount and the due date.
It reads the application's own turn data, since description is off by default
and amounts are never in telemetry. `by_id` reads the exported events.
"""

from commitment_examples.summarise import summarise
from conftest import commitment_events


def by_content(turns):
    return len({(t["action"], t["amount"], t["due_time"]) for t in turns})


def by_id(events):
    return len({e["attributes"]["gen_ai.commitment.id"] for e in events})


def test_content_matching_wrongly_merges_c2_into_c1(s1):
    assert by_content(s1.TURNS) == 1  # wrong: order B's refund collapsed into order A's


def test_id_matching_keeps_c1_and_c2_separate(s1):
    events = commitment_events(s1.run(with_ids=True))
    assert by_id(events) == 2


def test_both_outcomes_side_by_side(s1):
    events = commitment_events(s1.run(with_ids=True))
    assert (by_content(s1.TURNS), by_id(events)) == (1, 2)


def test_without_ids_reader_reports_unknown_not_content_match(s1):
    s = summarise(s1.run(with_ids=False)["records"])
    assert by_content(s1.TURNS) == 1  # what a heuristic would wrongly claim
    assert s["commitments"] is None and s["relationship_without_id"] == "unknown"
