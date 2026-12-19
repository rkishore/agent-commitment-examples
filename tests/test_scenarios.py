"""Expected counts and correlation for each scenario."""

from commitment_examples.summarise import summarise
from conftest import commitment_events


def test_s1_repeated_vs_separate_counts(s1):
    out = s1.run(with_ids=True)
    assert summarise(out["records"]) == {
        "events": 3,
        "message_references": 3,
        "distinct_commitment_ids": 2,
        "events_without_id": 0,
        "commitments": 2,
        "relationship_without_id": None,
    }
    ids = [e["attributes"]["gen_ai.commitment.id"] for e in commitment_events(out)]
    assert ids == ["C1", "C1", "C2"]


def test_s1_wednesday_not_merged_although_metadata_matches(s1):
    mon, _, wed = [e["attributes"] for e in commitment_events(s1.run())]
    same = ["gen_ai.commitment.due_time", "gen_ai.commitment.recipient.reference", "gen_ai.conversation.id"]
    assert all(mon[k] == wed[k] for k in same)
    assert mon["gen_ai.commitment.id"] != wed["gen_ai.commitment.id"]


def test_s1_variant_without_ids_is_unknown(s1):
    s = summarise(s1.run(with_ids=False)["records"])
    assert s["events"] == 3 and s["message_references"] == 3
    assert s["distinct_commitment_ids"] == 0
    assert s["commitments"] is None  # not 1, 2, or 3
    assert s["relationship_without_id"] == "unknown"


def test_s2_two_commitments_without_ids_not_merged(s2):
    out = s2.run()
    s = summarise(out["records"])
    assert s["events"] == 2 and s["message_references"] == 2
    assert s["commitments"] is None and s["relationship_without_id"] == "unknown"
    assert all("gen_ai.commitment.id" not in e["attributes"] for e in commitment_events(out))


def test_mixed_identified_and_unidentified_total_is_unknown():
    recs = [
        {"event_name": "gen_ai.commitment", "attributes": {"gen_ai.commitment.id": "C1", "gen_ai.commitment.message.id": "m1"}},
        {"event_name": "gen_ai.commitment", "attributes": {"gen_ai.commitment.message.id": "m2"}},
        {"event_name": "gen_ai.authorization.decision", "attributes": {}},
    ]
    s = summarise(recs)
    assert s["events"] == 2 and s["distinct_commitment_ids"] == 1
    assert s["commitments"] is None and s["relationship_without_id"] == "unknown"


def test_s3_commitment_and_decision_join_in_one_trace(s3):
    out = s3.run()
    decision = [r for r in out["records"] if r["event_name"] == "gen_ai.authorization.decision"]
    commitment = commitment_events(out)
    assert len(decision) == 1 and len(commitment) == 1
    d, c = decision[0], commitment[0]
    assert d["trace_id"] == c["trace_id"]
    did = d["attributes"]["gen_ai.authorization.decision.id"]
    assert c["attributes"]["gen_ai.authorization.decision.id"] == did
    tool = [sp for sp in out["spans"] if sp["name"].startswith("execute_tool")][0]
    assert tool["attributes"]["gen_ai.authorization.decision.id"] == did
    assert tool["context"]["trace_id"] == c["trace_id"]
    # The outcome lives on the decision event only.
    assert "gen_ai.authorization.decision.outcome" not in c["attributes"]
    assert c["attributes"]["gen_ai.commitment.due_time"] == "2026-12-18T17:00:00-05:00"


def test_s4_metadata_only_counts(s4):
    s = summarise(s4.run()["records"])
    assert s["events"] == 1 and s["commitments"] == 1


def test_events_correlated_to_invoke_agent_span(s1, s2, s3, s4):
    for out in (s1.run(), s1.run(with_ids=False), s2.run(), s3.run(), s4.run()):
        agents = {sp["context"]["span_id"]: sp for sp in out["spans"] if sp["name"].startswith("invoke_agent")}
        for r in out["records"]:
            assert r["span_id"] in agents, r["event_name"]
            assert r["trace_id"] == agents[r["span_id"]]["context"]["trace_id"]
            assert agents[r["span_id"]]["attributes"]["gen_ai.operation.name"] == "invoke_agent"


def test_event_shape_name_severity_body(s1, s3):
    for r in s1.run()["records"] + s3.run()["records"]:
        assert r["event_name"] in {"gen_ai.commitment", "gen_ai.authorization.decision"}
        assert r["severity_number"] == 9
        assert r["body"] is None


def test_s1_timestamps_are_message_times(s1):
    ts = [e["timestamp"] for e in commitment_events(s1.run())]
    assert ts == ["2026-12-14T15:00:00.000000Z", "2026-12-15T14:30:00.000000Z", "2026-12-16T19:15:00.000000Z"]


def test_summariser_reads_script_stdout(s1):
    import io
    from commitment_examples.summarise import _records
    buf = io.StringIO()
    s1.run(echo=buf)
    buf.write('# summary\n{\n  "x": 1\n}\n')
    assert summarise(_records(buf.getvalue().splitlines()))["commitments"] == 2
