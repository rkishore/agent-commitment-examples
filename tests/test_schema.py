"""Emitted records validate against schema/gen_ai.commitment.schema.json."""

import json
import re

import jsonschema
import pytest

from commitment_examples import telemetry as t
from conftest import ROOT, all_runs, commitment_events, fragments

SCHEMA = json.loads((ROOT / "schema" / "gen_ai.commitment.schema.json").read_text())
V = jsonschema.Draft202012Validator(SCHEMA)


def test_schema_is_valid():
    jsonschema.Draft202012Validator.check_schema(SCHEMA)


def test_schema_keys_match_emitter_names():
    commitment = {t.COMMITMENT_ID, t.COMMITMENT_TYPE, t.COMMITMENT_STRENGTH, t.COMMITMENT_DUE_TIME,
                  t.COMMITMENT_RECIPIENT_REFERENCE, t.COMMITMENT_MESSAGE_ID,
                  t.COMMITMENT_SUPERSEDES_MESSAGE_ID, t.COMMITMENT_SUPERSEDES_ID, t.COMMITMENT_DESCRIPTION}
    reused = {t.RESPONSE_ID, t.CONVERSATION_ID, t.AGENT_ID, t.AGENT_NAME}
    optional_844 = {t.AUTHORIZATION_DECISION_ID}  # depends on #844; not part of the base event
    assert set(SCHEMA["properties"]) == commitment | reused | optional_844
    # The gen_ai.commitment.* namespace is closed to exactly the SPEC v2.3 names.
    assert set(SCHEMA["propertyNames"]["then"]["enum"]) == commitment
    assert set(SCHEMA["properties"][t.COMMITMENT_STRENGTH]["enum"]) == t.STRENGTH_VALUES == {"explicit", "conditional"}
    assert "#844" in SCHEMA["properties"][t.AUTHORIZATION_DECISION_ID]["description"]
    assert "required" not in SCHEMA  # SPEC: no attribute is required


@pytest.mark.parametrize("capture", [None, "EVENT_ONLY"])
def test_all_emitted_commitment_events_validate(s1, s2, s3, s4, capture):
    n = 0
    for label, out, _ in all_runs(s1, s2, s3, s4, capture=capture):
        for e in commitment_events(out):
            V.validate(e["attributes"])
            n += 1
    assert n == 10


def due_ok(value):
    """Schema pattern and a real parse, as the emitter does."""
    return V.is_valid({"gen_ai.commitment.due_time": value}) and t.is_valid_due_time(value)


@pytest.mark.parametrize("bad", ["Friday", "2026-12-18T17:00:00", "18/12/2026", "2026-12-18 17:00-05:00",
                                 "2026-13-45", "2026-02-30T25:61Z", "2026-12-18T17:00:00+25:00"])
def test_due_time_must_be_date_or_offset_datetime(bad):
    assert not due_ok(bad)


def test_schema_pattern_alone_misses_impossible_day_parse_catches_it():
    assert V.is_valid({"gen_ai.commitment.due_time": "2026-02-30"})
    assert not t.is_valid_due_time("2026-02-30")


@pytest.mark.parametrize("good", ["2026-12-18", "2026-12-18T17:00:00-05:00", "2026-12-18T22:00:00Z"])
def test_due_time_accepts_spec_forms(good):
    assert due_ok(good)


def test_off_spec_commitment_attribute_rejected():
    assert not V.is_valid({"gen_ai.commitment.due": "2026-12-18"})
    # SPEC v2.3 rule 6: the condition of a conditional commitment is never recorded.
    assert not V.is_valid({"gen_ai.commitment.condition": "if the item is returned"})


def test_spec_v2_3_attributes_accepted():
    assert V.is_valid({"gen_ai.commitment.type": "refund", "gen_ai.commitment.strength": "explicit"})
    assert V.is_valid({"gen_ai.commitment.strength": "conditional"})
    assert V.is_valid({"gen_ai.commitment.id": "C1", "gen_ai.commitment.supersedes.message.id": "msg-tue"})
    assert V.is_valid({"gen_ai.commitment.id": "C3", "gen_ai.commitment.supersedes.message.id": "msg-wed",
                       "gen_ai.commitment.supersedes.id": "C2"})
    assert V.is_valid({"gen_ai.commitment.id": "C3", "gen_ai.commitment.supersedes.id": "C2"})


def test_supersession_attributes_require_a_commitment_id():
    # SPEC v2.3 rule 2: supersession attributes only on an event with gen_ai.commitment.id.
    assert not V.is_valid({"gen_ai.commitment.supersedes.id": "C2"})
    assert not V.is_valid({"gen_ai.commitment.supersedes.message.id": "msg-tue"})


def test_strength_outside_enum_rejected():
    assert not V.is_valid({"gen_ai.commitment.strength": "firm"})
    assert not V.is_valid({"gen_ai.commitment.strength": "Explicit"})


def test_base_event_valid_without_decision_id_and_link_still_accepted():
    # The base event never needs the #844 link; the optional extra is accepted.
    assert V.is_valid({"gen_ai.commitment.id": "C1", "gen_ai.commitment.strength": "explicit"})
    assert V.is_valid({"gen_ai.commitment.id": "C1", "gen_ai.authorization.decision.id": "decision_1"})


def test_other_namespaces_allowed():
    assert V.is_valid({"gen_ai.provider.name": "openai", "gen_ai.commitment.id": "C1"})


def test_emitter_keys_are_listed_in_schema(s1, s2, s3, s4):
    for label, out, _ in all_runs(s1, s2, s3, s4, capture="EVENT_ONLY"):
        for e in commitment_events(out):
            assert set(e["attributes"]) <= set(SCHEMA["properties"]), label


# Prototype convention for opaque values, so the test can be strict: a short
# prefix plus a counter or a weekday tag. SPEC only says IDs must not embed
# message text, amounts or user data; it does not prescribe a format.
OPAQUE = {
    t.COMMITMENT_ID: re.compile(r"^C\d+$"),
    t.COMMITMENT_MESSAGE_ID: re.compile(r"^msg-(\d+|mon|tue|wed)$"),
    t.COMMITMENT_SUPERSEDES_MESSAGE_ID: re.compile(r"^msg-(\d+|mon|tue|wed)$"),
    t.COMMITMENT_SUPERSEDES_ID: re.compile(r"^C\d+$"),
    t.COMMITMENT_RECIPIENT_REFERENCE: re.compile(r"^cust-\d+$"),
    t.RESPONSE_ID: re.compile(r"^resp-(\d+|mon|tue|wed)$"),
}


def test_ids_and_recipient_carry_no_content(s1, s2, s3, s4):
    email = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
    for label, out, turns in all_runs(s1, s2, s3, s4, capture="EVENT_ONLY"):
        frags = fragments(*(x["text"] for x in turns), *(x["description"] for x in turns))
        for e in commitment_events(out):
            a = e["attributes"]
            for k, pattern in OPAQUE.items():
                v = a.get(k)
                if v is None:
                    continue
                assert pattern.match(v), (label, k, v)
                assert not email.search(v), (label, k)
                tokens = set(re.split(r"[^a-z0-9]+", v.lower()))
                assert not (tokens & frags), (label, k, tokens & frags)
