"""Negative control: content matching merges distinct commitments; IDs do not.

Both matchers run on the same exported events from one scenario 1 run.

- by_content joins each event's `gen_ai.commitment.message.id` to the
  application's message store and order records (which stay out of
  telemetry) and keys on (promise wording, amount, due_time). This is the
  matching SPEC v2.2 rule 4 rules out.
- by_id keys on `gen_ai.commitment.id`.

The agent's sentence is identical on all three days and both orders are $150
due 2026-12-18, so content matching collapses C1 and C2 into one commitment.
"""

from commitment_examples.summarise import summarise
from conftest import commitment_events


def by_content(events, s1):
    keys = set()
    for e in events:
        a = e["attributes"]
        msg = s1.MESSAGES[a["gen_ai.commitment.message.id"]]
        amount = s1.ORDERS[msg["order"]]["amount"]
        keys.add((msg["text"], amount, a["gen_ai.commitment.due_time"]))
    return len(keys)


def by_id(events):
    return len({e["attributes"]["gen_ai.commitment.id"] for e in events})


def test_content_merges_c2_into_c1_while_id_keeps_them_apart(s1):
    events = commitment_events(s1.run(with_ids=True))
    assert len(events) == 3
    assert by_content(events, s1) == 1  # wrong: order B's refund folded into order A's
    assert by_id(events) == 2           # right: C1 (Mon, Tue) and C2 (Wed)


def test_control_detects_an_emitter_that_reuses_c1_for_wednesday(s1, monkeypatch):
    # Mutation check: if the producer wrongly reused C1 for Wednesday, the ID
    # count would drop to 1 and the assertion above (== 2) would fail.
    monkeypatch.setitem(s1.COMMITMENTS["refund-B"], "id", "C1")
    events = commitment_events(s1.run(with_ids=True))
    assert by_id(events) == 1
    assert by_id(events) != 2


def test_without_ids_reader_reports_unknown_not_content_match(s1):
    out = s1.run(with_ids=False)
    assert by_content(commitment_events(out), s1) == 1  # what a heuristic would wrongly claim
    s = summarise(out["records"])
    assert s["known_commitments"] == 0 and s["events_of_unknown_relationship"] == 3
