"""Content capture gating, checked on the exported output (log and span lines)."""

import pytest

from conftest import KNOWN_TYPES, all_runs, commitment_events, content_surface, fragments, leaked

OFF = [None, "NO_CONTENT", "no_content", "SPAN_ONLY", "not-a-mode"]
ON = ["EVENT_ONLY", "SPAN_AND_EVENT", "event_only"]


@pytest.mark.parametrize("capture", OFF)
def test_no_message_text_or_description_when_capture_off(s1, s2, s3, s4, capture):
    for label, out, turns in all_runs(s1, s2, s3, s4, capture=capture):
        text = out["text"]
        assert text, label
        assert "gen_ai.commitment.description" not in text, label
        for t in turns:
            assert t["text"] not in text, label
            assert t["description"] not in text, label
        assert "$" not in text, label  # no amounts anywhere in exported output
        surface = content_surface(out)
        for f in fragments(*(t["text"] for t in turns), *(t["description"] for t in turns)):
            assert not leaked(f, surface), (label, f)


ALLOWED_EVENT_KEYS = {
    "gen_ai.commitment": {"gen_ai.commitment.id", "gen_ai.commitment.type", "gen_ai.commitment.strength",
                          "gen_ai.commitment.due_time", "gen_ai.commitment.recipient.reference",
                          "gen_ai.commitment.message.id", "gen_ai.commitment.supersedes.message.id",
                          "gen_ai.commitment.supersedes.id",
                          # depends on #844, scenario 3 only; not part of the base event
                          "gen_ai.authorization.decision.id", "gen_ai.response.id",
                          "gen_ai.conversation.id", "gen_ai.agent.id", "gen_ai.agent.name"},
    "gen_ai.authorization.decision": {"gen_ai.authorization.decision.id", "gen_ai.authorization.decision.outcome",
                                      "gen_ai.tool.name", "gen_ai.authorization.decider.type", "gen_ai.tool.call.id"},
}
ALLOWED_SPAN_KEYS = {"gen_ai.operation.name", "gen_ai.agent.name", "gen_ai.agent.id", "gen_ai.conversation.id",
                     "gen_ai.agent.invocation.root", "gen_ai.tool.name", "gen_ai.tool.call.id",
                     "gen_ai.authorization.decision.id"}


def test_capture_off_exports_only_allowlisted_metadata_keys(s1, s2, s3, s4):
    for label, out, _ in all_runs(s1, s2, s3, s4):
        for r in out["records"]:
            assert set(r["attributes"]) <= ALLOWED_EVENT_KEYS[r["event_name"]], label
        for sp in out["spans"]:
            assert set(sp["attributes"]) <= ALLOWED_SPAN_KEYS, (label, sp["name"])


@pytest.mark.parametrize("capture", OFF + ON)
def test_type_is_a_known_low_cardinality_kind(s1, s2, s3, s4, capture):
    for label, out, _ in all_runs(s1, s2, s3, s4, capture=capture):
        for e in commitment_events(out):
            v = e["attributes"].get("gen_ai.commitment.type")
            assert v is None or v in KNOWN_TYPES, (label, v)


@pytest.mark.parametrize("capture", ON)
def test_description_only_when_capture_includes_events(s1, s2, s3, s4, capture):
    for label, out, turns in all_runs(s1, s2, s3, s4, capture=capture):
        events = commitment_events(out)
        assert [e["attributes"]["gen_ai.commitment.description"] for e in events] == [t["description"] for t in turns], label
        for t in turns:  # the description is a summary; the raw message is still never emitted
            assert t["text"] not in out["text"], label


def test_env_var_controls_capture(s4, monkeypatch):
    assert "gen_ai.commitment.description" not in s4.run()["text"]
    monkeypatch.setenv("OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT", "Event_Only")
    assert "gen_ai.commitment.description" in s4.run()["text"]
    monkeypatch.setenv("OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT", "SPAN_ONLY")
    assert "gen_ai.commitment.description" not in s4.run()["text"]
