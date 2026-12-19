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
    expected = {t.COMMITMENT_ID, t.COMMITMENT_DUE_TIME, t.COMMITMENT_RECIPIENT_REFERENCE,
                t.COMMITMENT_MESSAGE_ID, t.COMMITMENT_DESCRIPTION, t.AUTHORIZATION_DECISION_ID,
                t.RESPONSE_ID, t.CONVERSATION_ID, t.AGENT_ID, t.AGENT_NAME}
    assert set(SCHEMA["properties"]) == expected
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


def test_unknown_commitment_attribute_rejected():
    assert not V.is_valid({"gen_ai.commitment.due": "2026-12-18"})
    assert not V.is_valid({"gen_ai.commitment.type": "refund"})  # held back by SPEC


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
