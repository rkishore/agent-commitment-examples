"""rajeshsoma-git's correlation fixture, run through this prototype.

The 16 cases in tests/fixture/vectors.json are adapted from
https://github.com/rajeshsoma-git/genai-commitment-correlation-fixture at commit
3dfc7be (Apache-2.0, tests/fixture/LICENSE). They were converted to provisional
SPEC v2.3 names (tests/fixture/README.md); values and expected results are his.
Each case is emitted through `emit_commitment` and the SDK console exporter
(one pipeline per producer, so each record carries its producer on the
resource), and the exported JSON lines are read by the summariser. The result is
compared with his expected counts, groups and unresolved message references,
in the given order and reversed, as his fixture does. His scripts are not run.

One case ("absent fields and blank IDs remain unresolved") holds commitment IDs
that SPEC v2.3 rule 4 says are not identifiers ('', '  ', 17). The emitter
refuses to record them, so those events are written as a non-conforming
producer would write them: the same attributes, logged straight through the
SDK logger and exported by the same console exporter. The summariser reads
them as events without an ID, which is what the fixture expects.
"""

import json

import jsonschema
import pytest

from commitment_examples.summarise import message_reference_groups, summarise
from commitment_examples.telemetry import (
    COMMITMENT_EVENT, RECORD_FIELDS, emit_commitment, invoke_agent, is_identifier, ns, pipeline,
)
from opentelemetry.logs import SeverityNumber
from conftest import ROOT

DATA = json.loads((ROOT / "tests" / "fixture" / "vectors.json").read_text())
CASES = {c["name"]: c for c in DATA["cases"]}
SCHEMA = json.loads((ROOT / "schema" / "gen_ai.commitment.schema.json").read_text())

MIXED_IDS = "core five-event scenario"
BLANK_IDS = "absent fields and blank IDs remain unresolved"



def non_conforming(ev):
    """True if the event holds an ID value the emitter refuses (SPEC v2.3 rule 4)."""
    rec = ev["record"]
    values = [rec.get(k) for k in ("id", "supersedes_id", "supersedes_message_id")] + [ev.get("message_id")]
    return any(v is not None and not is_identifier(v) for v in values)


def emit_unchecked(p, ev, at, conversation_id):
    """What a producer that ignores rule 4 would export: the same attributes as
    `emit_commitment`, without its checks. Used only for the fixture's invalid IDs."""
    rec = ev["record"]
    attrs = {key: rec[f] for f, key in RECORD_FIELDS.items() if rec.get(f) is not None}
    extra = {"gen_ai.commitment.message.id": ev.get("message_id"),
             "gen_ai.authorization.decision.id": ev.get("decision_id"),
             "gen_ai.conversation.id": conversation_id, "gen_ai.agent.id": ev.get("agent_id")}
    attrs.update({k: v for k, v in extra.items() if v is not None})
    p.logger.emit(event_name=COMMITMENT_EVENT, timestamp=ns(at), severity_number=SeverityNumber.INFO,
                  attributes=attrs)


def export(events):
    """Emit each adapted event through the real export path, in order. Returns
    the exported log records (JSON lines parsed), in emission order."""
    pipes, out = {}, []
    try:
        for i, ev in enumerate(events):
            name = (ev["resource"] or {}).get("service.name")
            if name not in pipes:
                cm = pipeline(service_name=name)
                pipes[name] = (cm, cm.__enter__())
            p = pipes[name][1]
            before = len(p.exported_records())
            at = f"2026-12-20T10:{i:02d}:00Z"
            agent = ev.get("agent_id")
            with invoke_agent(p, agent_name=agent or "fixture-agent", agent_id=agent,
                              conversation_id="conv-fixture", at=at):
                if non_conforming(ev):
                    emit_unchecked(p, ev, f"2026-12-20T10:{i:02d}:01Z", "conv-fixture")
                else:
                    emit_commitment(p, ev["record"], at=f"2026-12-20T10:{i:02d}:01Z",
                                    message_id=ev.get("message_id"), decision_id=ev.get("decision_id"),
                                    agent_id=agent, conversation_id="conv-fixture")
            new = p.exported_records()[before:]
            assert len(new) == 1
            out += new
    finally:
        for cm, _ in pipes.values():
            cm.__exit__(None, None, None)
    return out


def in_fixture_shape(records):
    """Our summary and reference groups in the converted fixture's terms."""
    s = summarise(records)
    g = message_reference_groups(records)
    assert all(p[0] is None for p in (x["producer"] for x in g["groups"]))  # no namespace in the fixture
    return {
        "events": s["events"],
        "known_commitments": s["known_commitments"],
        "events_of_unknown_relationship": s["events_of_unknown_relationship"],
        "groups": [{"service.name": x["producer"][1], "gen_ai.commitment.id": x["id"],
                    "message_refs": [[x["producer"][1], m] for m in x["message_ids"]]}
                   for x in g["groups"]],
        "unresolved_message_refs": [[p[1] if p else None, m] for p, m in g["unresolved"]],
    }


def check(case):
    records = export(case["events"])
    assert in_fixture_shape(records) == case["expected"]
    # His fixture also checks each case in reverse order.
    assert in_fixture_shape(export(list(reversed(case["events"])))) == case["expected"]
    return records


def test_missing_id_stays_unknown_alongside_known_ids():
    """The case rajeshsoma-git asked to start with (#866, comment 7889601415):
    an event without gen_ai.commitment.id stays of unknown relationship even
    when the other events carry IDs. His core five-event case: 3 known
    commitments (shop C1, C2 and app-B's C1) plus 1 event of unknown
    relationship (m4), which is neither merged with C1 nor counted as a fourth
    commitment (SPEC v2.3 rules 3-4)."""
    case = CASES[MIXED_IDS]
    records = check(case)
    s = summarise(records)
    assert s["summary"] == "3 known commitments plus 1 events of unknown relationship"
    m4 = [r for r in records if r["attributes"]["gen_ai.commitment.message.id"] == "m4"]
    assert len(m4) == 1 and "gen_ai.commitment.id" not in m4[0]["attributes"]
    grouped = {m for x in message_reference_groups(records)["groups"] for m in x["message_ids"]}
    assert "m4" not in grouped


@pytest.mark.parametrize("name", [n for n in CASES if n != MIXED_IDS])
def test_fixture_case(name):
    check(CASES[name])


def test_blank_id_case_without_the_invalid_ids():
    """The blank-ID case without the IDs rule 4 rejects: an absent ID and a
    blank producer scope (no service.name, so the SDK default unknown_service)
    are both unknown relationship."""
    case = CASES[BLANK_IDS]
    events = [e for e in case["events"] if "id" not in e["record"] or e["resource"] is None]
    assert [e["message_id"] for e in events] == ["m1", "m5"]
    got = in_fixture_shape(export(events))
    assert got["known_commitments"] == 0 and got["events_of_unknown_relationship"] == 2
    assert got["unresolved_message_refs"] == [[None, "m5"], ["app-A", "m1"]]


def test_invalid_ids_are_exactly_the_three_rule_4_rejects():
    """The fixture's blank-ID case holds '', '  ' and 17 (m2-m4); nothing else in
    the 16 cases is non-conforming, so every other event goes through the emitter."""
    bad = [(name, ev["message_id"], ev["record"]["id"]) for name, c in CASES.items()
           for ev in c["events"] if non_conforming(ev)]
    assert bad == [(BLANK_IDS, "m2", ""), (BLANK_IDS, "m3", "  "), (BLANK_IDS, "m4", 17)]


@pytest.mark.parametrize("bad_id", ["", "  ", 17])
def test_emitter_refuses_the_fixture_invalid_ids(bad_id):
    with pipeline(service_name="app-A") as p:
        with pytest.raises(ValueError, match="rule 4"):
            emit_commitment(p, {"id": bad_id}, at="2026-12-20T10:00:00Z", message_id="m")
        assert p.exported_records() == []


def test_schema_rejects_all_three_invalid_ids():
    """SPEC v2.3 rule 4 in the schema: '' and 17 (string, minLength 1) and a
    whitespace-only ID (pattern \\S) are all rejected."""
    v = jsonschema.Draft202012Validator(SCHEMA)
    by_msg = {r["attributes"]["gen_ai.commitment.message.id"]: r["attributes"]
              for r in export(CASES[BLANK_IDS]["events"])}
    assert not v.is_valid(by_msg["m2"]) and not v.is_valid(by_msg["m3"]) and not v.is_valid(by_msg["m4"])


def test_all_other_adapted_events_validate_against_schema():
    v = jsonschema.Draft202012Validator(SCHEMA)
    n = 0
    for name, case in CASES.items():
        if name == BLANK_IDS:
            continue
        for r in export(case["events"]):
            v.validate(r["attributes"])
            n += 1
    assert n == 34


def test_attribution_is_recorded_with_the_data():
    src = DATA["_source"]
    assert src["commit"].startswith("3dfc7be") and "Apache-2.0" in src["licence"]
    assert "rajeshsoma-git/genai-commitment-correlation-fixture" in src["repository"]
    assert len(CASES) == 16
    assert "Apache License" in (ROOT / "tests" / "fixture" / "LICENSE").read_text()
