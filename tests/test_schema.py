"""Emitted records validate against schema/gen_ai.commitment.schema.json."""

import json
import re

import jsonschema
import pytest

from commitment_examples import telemetry as t
from conftest import ROOT, all_runs, commitment_events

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


@pytest.mark.parametrize("bad", ["Friday", "2026-12-18T17:00:00", "18/12/2026", "2026-12-18 17:00-05:00"])
def test_due_time_must_be_date_or_offset_datetime(bad):
    assert not V.is_valid({"gen_ai.commitment.due_time": bad})


@pytest.mark.parametrize("good", ["2026-12-18", "2026-12-18T17:00:00-05:00", "2026-12-18T22:00:00Z"])
def test_due_time_accepts_spec_forms(good):
    assert V.is_valid({"gen_ai.commitment.due_time": good})


def test_unknown_attribute_rejected():
    assert not V.is_valid({"gen_ai.commitment.due": "2026-12-18"})


def test_ids_and_recipient_carry_no_content(s1, s2, s3, s4):
    email = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
    phone = re.compile(r"\+?\d[\d\s().-]{7,}\d")
    for label, out, turns in all_runs(s1, s2, s3, s4, capture="EVENT_ONLY"):
        for e in commitment_events(out):
            a = e["attributes"]
            for k in (t.COMMITMENT_ID, t.COMMITMENT_MESSAGE_ID, t.COMMITMENT_RECIPIENT_REFERENCE):
                v = a.get(k, "")
                assert "$" not in v and " " not in v, (label, k)
                assert not email.search(v) and not phone.search(v), (label, k)
