"""SPEC v2.3.1 rules 3-4: values that are not identifiers.

A commitment ID, message ID or supersession reference that is not a string, is
empty or is whitespace-only is not an identifier, and an empty or
whitespace-only `service.name` does not identify a producer; a blank
`service.namespace` is read as not set. The emitter and pipeline refuse such
values. The summariser reads an event that carries one (as
a non-conforming producer might export it) as if the value were absent, and
compares identifiers exactly as recorded.

The non-conforming records are made by editing records exported through the
real pipeline, since the emitter will not produce them.
"""

import copy

import pytest

from commitment_examples.summarise import message_reference_groups, summarise
from commitment_examples.telemetry import emit_commitment, invoke_agent, pipeline

AT = "2026-12-20T10:00:00Z"


def export(records_and_msgs, service_name="support-agent", conversation_id="conv-1"):
    with pipeline(service_namespace="shop", service_name=service_name) as p:
        with invoke_agent(p, agent_name="a", agent_id=None, conversation_id=conversation_id, at=AT):
            for rec, msg in records_and_msgs:
                emit_commitment(p, rec, at=AT, message_id=msg, conversation_id=conversation_id)
        return p.exported_records()


def with_attr(record, key, value):
    r = copy.deepcopy(record)
    r["attributes"][key] = value
    return r


@pytest.mark.parametrize("field", ["id", "supersedes_id", "supersedes_message_id"])
@pytest.mark.parametrize("bad", ["", "  ", "\t", 17])
def test_emitter_refuses_non_identifier_record_values(field, bad):
    rec = {"id": "C2", field: bad}
    with pipeline(service_name="support-agent") as p:
        with pytest.raises(ValueError, match="rule 4"):
            emit_commitment(p, rec, at=AT, message_id="m1")
        assert p.exported_records() == []


@pytest.mark.parametrize("bad", ["", "  ", 17])
def test_emitter_refuses_non_identifier_message_id(bad):
    with pipeline(service_name="support-agent") as p:
        with pytest.raises(ValueError, match="rule 4"):
            emit_commitment(p, {"id": "C1"}, at=AT, message_id=bad)


@pytest.mark.parametrize("bad", ["", "   "])
def test_pipeline_refuses_blank_service_name(bad):
    with pytest.raises(ValueError):
        with pipeline(service_name=bad):
            pass


@pytest.mark.parametrize("bad", ["", "  ", "\t", 17, ["C1"]])
def test_non_identifier_commitment_id_is_read_as_no_id(bad):
    (good,) = export([({"id": "C1"}, "m1")])
    rec = with_attr(good, "gen_ai.commitment.id", bad)
    s = summarise([rec])
    assert (s["known_commitments"], s["events_without_id"], s["events_of_unknown_relationship"]) == (0, 1, 1)
    g = message_reference_groups([rec])
    assert g["groups"] == [] and g["unresolved"] == [(("shop", "support-agent"), "m1")]


@pytest.mark.parametrize("bad", ["", "  ", 17])
def test_non_identifier_message_id_is_read_as_absent(bad):
    (good,) = export([({"id": "C1"}, "m1")])
    rec = with_attr(good, "gen_ai.commitment.message.id", bad)
    s = summarise([rec])
    assert (s["message_references"], s["known_commitments"]) == (0, 1)
    assert message_reference_groups([rec])["groups"][0]["message_ids"] == [None]


@pytest.mark.parametrize("key", ["gen_ai.commitment.supersedes.id", "gen_ai.commitment.supersedes.message.id"])
@pytest.mark.parametrize("bad", ["", "  ", 17])
def test_non_identifier_supersession_reference_asserts_nothing(key, bad):
    """C2 replaces C1 (pair resolves). Breaking either reference leaves C1 not replaced."""
    records = export([({"id": "C1"}, "m1"), ({"id": "C2", "supersedes_id": "C1", "supersedes_message_id": "m1"}, "m2")])
    assert summarise(records)["replaced_commitment_ids"] == 1
    broken = [records[0], with_attr(records[1], key, bad)]
    s = summarise(broken)
    assert (s["replaced_commitment_ids"], s["known_commitments"]) == (0, 2)


@pytest.mark.parametrize("bad", ["", "  ", "\t", 17])
def test_blank_or_non_string_service_name_is_not_a_producer(bad):
    (good,) = export([({"id": "C1"}, "m1")])
    rec = copy.deepcopy(good)
    rec["resource"]["attributes"]["service.name"] = bad
    s = summarise([rec])
    assert (s["known_commitments"], s["events_without_producer"]) == (0, 1)
    assert message_reference_groups([rec])["unresolved"] == [(None, "m1")]


def test_identifiers_are_compared_exactly():
    """No trimming or case folding: 'C1', ' C1' and 'c1' are three commitments,
    and supersedes.id 'c1' does not name 'C1'."""
    records = export([({"id": "C1"}, "m1"), ({"id": " C1"}, "m2"), ({"id": "c1"}, "m3"),
                      ({"id": "C9", "supersedes_id": "C1 "}, "m4")])
    s = summarise(records)
    assert (s["distinct_commitment_ids"], s["replaced_commitment_ids"], s["known_commitments"]) == (4, 0, 4)


@pytest.mark.parametrize("bad", ["", "   ", "\t"])
def test_pipeline_refuses_blank_service_namespace(bad):
    with pytest.raises(ValueError):
        with pipeline(service_name="support-agent", service_namespace=bad):
            pass


@pytest.mark.parametrize("bad", ["", "  ", "\t", 17])
def test_blank_service_namespace_is_read_as_not_set(bad):
    """SPEC v2.3.1 rule 3: a blank namespace is not a separate scope. C1 with a
    blank namespace and C1 with no namespace (same service.name) are one commitment."""
    records = export([({"id": "C1"}, "m1"), ({"id": "C1"}, "m2")])
    blank, unset = copy.deepcopy(records[0]), copy.deepcopy(records[1])
    blank["resource"]["attributes"]["service.namespace"] = bad
    del unset["resource"]["attributes"]["service.namespace"]
    s = summarise([blank, unset])
    assert (s["distinct_commitment_ids"], s["known_commitments"], s["events_of_unknown_relationship"]) == (1, 1, 0)
    (group,) = message_reference_groups([blank, unset])["groups"]
    assert group["message_ids"] == ["m1", "m2"]
