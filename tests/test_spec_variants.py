"""SPEC v2.3 section 6 variants (a)-(f), each applied to the base table.

The base table is scenario 1 (examples/repeated_vs_separate.py): C1 on Mon and
Tue, C2 on Wed, one producer (shop / support-agent). Each variant adds the
event(s) SPEC v2.3 section 6 describes, emitted through `emit_commitment` and
the SDK console exporter, and checks the expected result read from the
exported records. The fixture cases (test_fixture_vectors.py) cover similar
ground with his own data; these use the SPEC's table so its stated numbers are
checked as written.
"""

import pytest

from commitment_examples.summarise import message_reference_groups, summarise
from commitment_examples.telemetry import emit_commitment, invoke_agent, pipeline
from conftest import load_example

S1 = load_example("repeated_vs_separate")
NS, NAME = S1.SERVICE_NAMESPACE, S1.SERVICE_NAME
THU, FRI = "2026-12-17T11:00:00-05:00", "2026-12-18T11:00:00-05:00"

# Records added by the variants, as the application's commitment records hold
# them after the change (SPEC v2.3 rule 11).
REVISED_A = {**S1.COMMITMENTS["refund-A"], "due_time": "2026-12-21", "supersedes_message_id": "msg-tue",
             "description": "refund $150 for order A"}
AMOUNT_A = {**S1.COMMITMENTS["refund-A"], "supersedes_message_id": "msg-tue",
            "description": "refund $200 for order A"}
CREDIT_B = {"id": "C3", "type": "store_credit", "strength": "explicit", "due_time": "2026-12-18",
            "recipient_reference": S1.RECIPIENT, "supersedes_message_id": "msg-wed", "supersedes_id": "C2",
            "description": "store credit for order B"}
RESHIP_B = {"id": "C3", "type": "reshipment", "strength": "conditional", "due_time": "2026-12-21",
            "recipient_reference": S1.RECIPIENT, "description": "reshipment for order B"}
CALLBACK = {"id": "C4", "type": "callback", "recipient_reference": S1.RECIPIENT}
REPEAT_A_NO_ID = {k: v for k, v in S1.COMMITMENTS["refund-A"].items() if k != "id"}


def emit(p, record, at, message_id):
    with invoke_agent(p, agent_name=S1.AGENT, agent_id=None, conversation_id=S1.CONVERSATION, at=at):
        emit_commitment(p, record, at=at, message_id=message_id, conversation_id=S1.CONVERSATION,
                        agent_name=S1.AGENT)


def run(extra=(), capture=None, service_name=NAME):
    """Base table plus `extra` turns [(record, at, message_id)] from one producer."""
    with pipeline(capture=capture, service_namespace=NS, service_name=service_name) as p:
        for t in S1.TURNS:
            emit(p, S1.COMMITMENTS[t["commitment"]], t["at"], t["message_id"])
        for record, at, msg in extra:
            emit(p, record, at, msg)
        return p.exported_records(), p.exported_text()


def attrs(records, msg):
    (a,) = [r["attributes"] for r in records if r["attributes"].get("gen_ai.commitment.message.id") == msg]
    return a


def counts(s):
    return (s["events"], s["message_references"], s["distinct_commitment_ids"], s["known_commitments"],
            s["events_of_unknown_relationship"])


def test_a_revision_keeps_the_id_and_count():
    records, _ = run([(REVISED_A, THU, "msg-thu")])
    s = summarise(records)
    assert counts(s) == (4, 4, 2, 2, 0)
    thu, tue = attrs(records, "msg-thu"), attrs(records, "msg-tue")
    assert thu["gen_ai.commitment.id"] == tue["gen_ai.commitment.id"] == "C1"
    assert thu["gen_ai.commitment.supersedes.message.id"] == "msg-tue"
    assert "gen_ai.commitment.supersedes.id" not in thu
    # Each event carries its own terms: the original due time is not carried over.
    assert (tue["gen_ai.commitment.due_time"], thu["gen_ai.commitment.due_time"]) == ("2026-12-18", "2026-12-21")
    assert s["replaced_commitment_ids"] == 0


def test_b_producer_collision_is_two_commitments():
    base, _ = run()
    with pipeline(service_namespace=NS, service_name="billing-agent") as p:
        emit(p, {"id": "C1", "type": "refund", "strength": "explicit"}, THU, "msg-bill-1")
        billing = p.exported_records()
    s = summarise(base + billing)
    assert (s["distinct_commitment_ids"], s["known_commitments"], s["events_of_unknown_relationship"]) == (3, 3, 0)
    c1 = [x["producer"] for x in message_reference_groups(base + billing)["groups"] if x["id"] == "C1"]
    assert sorted(c1) == [(NS, "billing-agent"), (NS, NAME)]
    assert summarise(billing + base) == s


@pytest.mark.parametrize("with_message_ref", [True, False])
def test_c_replacement_with_new_id(with_message_ref):
    record = dict(CREDIT_B)
    if not with_message_ref:  # sub-case: supersedes.id alone names commitment C2
        del record["supersedes_message_id"]
    records, _ = run([(record, THU, "msg-thu")])
    s = summarise(records)
    assert (s["events"], s["distinct_commitment_ids"], s["replaced_commitment_ids"], s["known_commitments"]) == (4, 3, 1, 2)
    assert s["summary"] == "2 known commitments plus 0 events of unknown relationship"
    assert summarise(list(reversed(records))) == s
    thu = attrs(records, "msg-thu")
    assert thu["gen_ai.commitment.supersedes.id"] == "C2"
    assert ("gen_ai.commitment.supersedes.message.id" in thu) is with_message_ref


def test_d_amount_only_revision_differs_only_by_message_and_reference():
    records, text = run([(AMOUNT_A, THU, "msg-thu")])
    assert counts(summarise(records))[2:4] == (2, 2)
    tue, thu = attrs(records, "msg-tue"), attrs(records, "msg-thu")
    diff = {k for k in tue.keys() | thu.keys() if tue.get(k) != thu.get(k)}
    assert diff == {"gen_ai.commitment.message.id", "gen_ai.commitment.supersedes.message.id"}
    assert "$" not in text
    # Attribute values only: trace and span ids are random hex and may contain digits.
    assert "200" not in " ".join(str(v) for r in records for v in r["attributes"].values())
    on, _ = run([(AMOUNT_A, THU, "msg-thu")], capture="EVENT_ONLY")
    assert attrs(on, "msg-thu")["gen_ai.commitment.description"] == "refund $200 for order A"


def test_e_conditional_and_omitted_strength():
    records, text = run([(RESHIP_B, THU, "msg-thu"), (CALLBACK, FRI, "msg-fri")])
    s = summarise(records)
    # Base C1, C2 plus C3 and C4.
    assert (s["distinct_commitment_ids"], s["known_commitments"], s["replaced_commitment_ids"]) == (4, 4, 0)
    thu, fri = attrs(records, "msg-thu"), attrs(records, "msg-fri")
    assert thu["gen_ai.commitment.strength"] == "conditional"
    assert not {"gen_ai.commitment.supersedes.id", "gen_ai.commitment.supersedes.message.id"} & thu.keys()
    assert "gen_ai.commitment.strength" not in fri and "gen_ai.commitment.due_time" not in fri
    assert "courier" not in text.lower() and "pickup" not in text.lower()
    on, on_text = run([(RESHIP_B, THU, "msg-thu")], capture="EVENT_ONLY")
    assert attrs(on, "msg-thu")["gen_ai.commitment.description"] == "reshipment for order B"
    assert "courier" not in on_text.lower()


def test_f_mixed_ids_report_known_plus_unknown():
    records, _ = run([(REPEAT_A_NO_ID, THU, "msg-thu")])
    s = summarise(records)
    assert counts(s) == (4, 4, 2, 2, 1)
    assert s["summary"] == "2 known commitments plus 1 events of unknown relationship"
    g = message_reference_groups(records)
    assert g["unresolved"] == [((NS, NAME), "msg-thu")]
    c1 = [x for x in g["groups"] if x["id"] == "C1"][0]
    assert c1["message_ids"] == ["msg-mon", "msg-tue"]  # not merged although all terms match
    assert summarise(list(reversed(records))) == s


# ---- Replacement edge cases (rules 2-3: references resolve only within the
# same producer; a pair that does not resolve changes no count) -------------


def test_c_replacement_from_another_producer_does_not_resolve():
    """billing-agent's C3 names supersedes.id C2, but C2 belongs to shop's
    support-agent. References resolve only within the same producer, so shop's
    C2 is not replaced."""
    base, _ = run()
    record = {k: v for k, v in CREDIT_B.items() if k != "supersedes_message_id"}
    with pipeline(service_namespace=NS, service_name="billing-agent") as p:
        emit(p, record, THU, "msg-bill-thu")
        billing = p.exported_records()
    s = summarise(base + billing)
    assert s["replaced_commitment_ids"] == 0
    assert (s["distinct_commitment_ids"], s["known_commitments"]) == (3, 3)
    assert summarise(base)["known_commitments"] == 2  # shop's count unchanged by billing's event
    assert summarise(billing + base) == s


@pytest.mark.parametrize("message_ref", ["msg-nonexistent", "msg-mon"])
def test_c_supersedes_pair_that_does_not_resolve_asserts_nothing(message_ref):
    """C3 sets supersedes.id C2 with a supersedes.message.id that names no
    earlier event of C2: either no such message, or msg-mon, which recorded C1.
    The pair does not resolve, so C2 is not replaced and the count is unchanged."""
    record = {**CREDIT_B, "supersedes_message_id": message_ref}
    records, _ = run([(record, THU, "msg-thu")])
    s = summarise(records)
    assert (s["distinct_commitment_ids"], s["replaced_commitment_ids"], s["known_commitments"]) == (3, 0, 3)
    assert summarise(list(reversed(records))) == s


def test_c_supersedes_pair_across_conversations_does_not_resolve():
    """The pair names msg-wed of C2, but the replacing event carries a different
    gen_ai.conversation.id, so the reference does not resolve (rule 2)."""
    with pipeline(service_namespace=NS, service_name=NAME) as p:
        for t in S1.TURNS:
            emit(p, S1.COMMITMENTS[t["commitment"]], t["at"], t["message_id"])
        with invoke_agent(p, agent_name=S1.AGENT, agent_id=None, conversation_id="conv-other", at=THU):
            emit_commitment(p, CREDIT_B, at=THU, message_id="msg-thu", conversation_id="conv-other",
                            agent_name=S1.AGENT)
        records = p.exported_records()
    s = summarise(records)
    assert (s["replaced_commitment_ids"], s["known_commitments"]) == (0, 3)


def test_groups_keep_repeated_message_references():
    """A redelivered event (C1 recorded twice for the same message) gives two
    entries in its group: one per event, repeats kept."""
    records, _ = run([(S1.COMMITMENTS["refund-A"], THU, "msg-tue")])
    c1 = [x for x in message_reference_groups(records)["groups"] if x["id"] == "C1"][0]
    assert c1["message_ids"] == ["msg-mon", "msg-tue", "msg-tue"]
    s = summarise(records)
    assert (s["events"], s["message_references"], s["known_commitments"]) == (4, 3, 2)
