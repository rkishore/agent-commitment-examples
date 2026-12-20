"""Revision regression: what a repeated ID does and does not tell a reader.

Based on the cases arjun2075 described in #866
(https://github.com/open-telemetry/semantic-conventions-genai/issues/866#issuecomment-7887280573).
Written for this repo from his description; no code is copied from his comment.

One producer. Message m1 states a $100 refund by 2027-01-01 under C1. Message
m2 keeps C1 and states:
  A  $100 by 2027-01-01 (baseline repeat)
  B  $200 by 2027-02-01 -> only due_time differs from A
  C  $200 by 2027-01-01, revision reference left out on purpose -> exported
     attributes identical to A with content capture off
  D  as C, with supersedes.message.id = m1 -> only that attribute is added
All four count one commitment, in either order. With content capture off no
"$" or amount is exported; with EVENT_ONLY the description tells A from C.
C is kept as a regression test: without the reference, "unchanged" would be a
guess (SPEC v2.2 rule 2).
"""

import pytest

from commitment_examples.summarise import summarise
from commitment_examples.telemetry import emit_commitment, invoke_agent, pipeline

JAN, FEB = "2027-01-01", "2027-02-01"
CASES = {
    "A": dict(amount=100, due=JAN, ref=False),
    "B": dict(amount=200, due=FEB, ref=False),
    "C": dict(amount=200, due=JAN, ref=False),
    "D": dict(amount=200, due=JAN, ref=True),
}


def records_for(case):
    """The application's record of C1 as it stands at m1 and at m2 (rule 11)."""
    c = CASES[case]
    first = {"id": "C1", "type": "refund", "strength": "explicit", "due_time": JAN,
             "description": "refund of 100 dollars ($100)"}
    second = {**first, "due_time": c["due"], "description": f"refund of {c['amount']} dollars (${c['amount']})"}
    if c["ref"]:
        second["supersedes_message_id"] = "m1"
    return [("m1", first, "2026-12-20T09:00:00Z"), ("m2", second, "2026-12-20T09:05:00Z")]


def export(case, capture=None):
    with pipeline(capture=capture, service_namespace="shop", service_name="support-agent") as p:
        for msg, record, at in records_for(case):
            with invoke_agent(p, agent_name="support-agent", agent_id=None, conversation_id="conv-r", at=at):
                emit_commitment(p, record, at=at, message_id=msg, conversation_id="conv-r",
                                agent_name="support-agent")
        return p.exported_records(), p.exported_text()


def second_event(case, capture=None):
    records, _ = export(case, capture)
    assert [r["attributes"]["gen_ai.commitment.message.id"] for r in records] == ["m1", "m2"]
    return records[1]["attributes"]


def diff(x, y):
    return {k for k in x.keys() | y.keys() if x.get(k) != y.get(k)}


@pytest.mark.parametrize("case", sorted(CASES))
def test_one_commitment_in_any_order(case):
    records, _ = export(case)
    s = summarise(records)
    assert s["known_commitments"] == 1 and s["distinct_commitment_ids"] == 1
    assert s["events_of_unknown_relationship"] == 0
    assert summarise(list(reversed(records))) == s


@pytest.mark.parametrize("case", sorted(CASES))
def test_no_amount_exported_with_content_capture_off(case):
    records, text = export(case)
    assert "$" not in text
    # Attribute values only: trace and span ids are random hex and may contain digits.
    values = " ".join(str(v) for r in records for v in r["attributes"].values())
    assert "100" not in values and "200" not in values and "dollars" not in text


def test_first_event_is_the_same_in_every_case():
    firsts = [export(c)[0][0]["attributes"] for c in sorted(CASES)]
    assert all(f == firsts[0] for f in firsts)


def test_b_only_due_time_differs_from_a():
    a, b = second_event("A"), second_event("B")
    assert diff(a, b) == {"gen_ai.commitment.due_time"}
    assert b["gen_ai.commitment.due_time"] == FEB


def test_c_is_indistinguishable_from_a_without_content():
    # The deliberately incomplete case: the amount changed, no reference was
    # recorded, so the exported attributes give a reader nothing to go on.
    assert second_event("C") == second_event("A")


def test_d_adds_only_the_revision_reference():
    a, d = second_event("A"), second_event("D")
    assert diff(a, d) == {"gen_ai.commitment.supersedes.message.id"}
    assert d["gen_ai.commitment.supersedes.message.id"] == "m1"
    assert "gen_ai.commitment.supersedes.id" not in d  # reserved for a new-ID replacement


def test_event_only_description_tells_a_from_c():
    a, c = second_event("A", "EVENT_ONLY"), second_event("C", "EVENT_ONLY")
    assert diff(a, c) == {"gen_ai.commitment.description"}
    assert "$100" in a["gen_ai.commitment.description"]
    assert "$200" in c["gen_ai.commitment.description"]
