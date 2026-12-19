"""Content capture gating, checked on the exported output (log and span lines)."""

import pytest

from conftest import all_runs, commitment_events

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
