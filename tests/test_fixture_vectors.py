"""rajeshsoma-git's correlation fixture, run through this prototype.

The 16 cases in tests/fixture/vectors.json are adapted from
https://github.com/rajeshsoma-git/genai-commitment-correlation-fixture at commit
3dfc7be (Apache-2.0, tests/fixture/LICENSE). They were converted to provisional
SPEC v2.2 names (tests/fixture/README.md); values and expected results are his.
Each case is emitted through `emit_commitment` and the SDK console exporter
(one pipeline per producer, so each record carries its producer on the
resource), and the exported JSON lines are read by the summariser. The result is
compared with his expected counts, groups and unresolved message references,
in the given order and reversed, as his fixture does. His scripts are not run.
"""

import json

import jsonschema
import pytest

from commitment_examples.summarise import message_reference_groups, summarise
from commitment_examples.telemetry import emit_commitment, invoke_agent, pipeline
from conftest import ROOT

DATA = json.loads((ROOT / "tests" / "fixture" / "vectors.json").read_text())
CASES = {c["name"]: c for c in DATA["cases"]}
SCHEMA = json.loads((ROOT / "schema" / "gen_ai.commitment.schema.json").read_text())

MIXED_IDS = "core five-event scenario"
BLANK_IDS = "absent fields and blank IDs remain unresolved"

# Cases whose expected result this prototype does not reproduce. Not changed in
# the data or the code: listed as a SPEC v2.2 / fixture disagreement.
XFAIL = {
    BLANK_IDS: (
        "SPEC v2.2 does not say how a blank, whitespace-only or non-string gen_ai.commitment.id "
        "is read. The fixture treats '', '  ' and 17 as no ID; the emitter passes them through and "
        "the summariser counts them as three known IDs (0 known/5 unknown expected, 3/2 actual). "
        "The schema rejects '' and 17 (string, minLength 1) but accepts '  '."
    ),
}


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
    commitment (SPEC v2.2 rules 3-4)."""
    case = CASES[MIXED_IDS]
    records = check(case)
    s = summarise(records)
    assert s["summary"] == "3 known commitments plus 1 events of unknown relationship"
    m4 = [r for r in records if r["attributes"]["gen_ai.commitment.message.id"] == "m4"]
    assert len(m4) == 1 and "gen_ai.commitment.id" not in m4[0]["attributes"]
    grouped = {m for x in message_reference_groups(records)["groups"] for m in x["message_ids"]}
    assert "m4" not in grouped


@pytest.mark.parametrize("name", [
    pytest.param(n, marks=pytest.mark.xfail(reason=XFAIL[n], strict=True)) if n in XFAIL else n
    for n in CASES if n != MIXED_IDS
])
def test_fixture_case(name):
    check(CASES[name])


def test_blank_id_case_without_the_disputed_ids():
    """Our subset of the blank-ID case, outside the disagreement: an absent ID
    and a blank producer scope (no service.name, so the SDK default
    unknown_service) are both unknown relationship."""
    case = CASES[BLANK_IDS]
    events = [e for e in case["events"] if "id" not in e["record"] or e["resource"] is None]
    assert [e["message_id"] for e in events] == ["m1", "m5"]
    got = in_fixture_shape(export(events))
    assert got["known_commitments"] == 0 and got["events_of_unknown_relationship"] == 2
    assert got["unresolved_message_refs"] == [[None, "m5"], ["app-A", "m1"]]


def test_schema_rejects_two_of_the_three_disputed_ids():
    """Documents the gap behind the xfail: the schema rejects '' and 17 but not
    a whitespace-only ID."""
    v = jsonschema.Draft202012Validator(SCHEMA)
    by_msg = {r["attributes"]["gen_ai.commitment.message.id"]: r["attributes"]
              for r in export(CASES[BLANK_IDS]["events"])}
    assert not v.is_valid(by_msg["m2"]) and not v.is_valid(by_msg["m4"])
    assert v.is_valid(by_msg["m3"])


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
