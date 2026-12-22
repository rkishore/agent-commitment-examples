"""Expected counts and correlation for each scenario."""

from commitment_examples.summarise import summarise
from conftest import commitment_events, turns_of


def test_s1_repeated_vs_separate_counts(s1):
    out = s1.run(with_ids=True)
    assert summarise(out["records"]) == {
        "events": 3,
        "message_references": 3,
        "distinct_commitment_ids": 2,
        "replaced_commitment_ids": 0,
        "events_without_id": 0,
        "events_without_producer": 0,
        "known_commitments": 2,
        "events_of_unknown_relationship": 0,
        "summary": "2 known commitments plus 0 events of unknown relationship",
        "malformed_id_events": 0,
        "missing_id_events": 0,
    }
    ids = [e["attributes"]["gen_ai.commitment.id"] for e in commitment_events(out)]
    assert ids == ["C1", "C1", "C2"]


def test_s1_type_and_strength_as_in_spec_section_6(s1):
    for with_ids in (True, False):
        for e, t in zip(commitment_events(s1.run(with_ids=with_ids)), turns_of(s1)):
            a = e["attributes"]
            assert a["gen_ai.commitment.type"] == "refund"
            assert a["gen_ai.commitment.strength"] == "explicit"
            # SPEC v2.3 rule 11: read from the application's commitment record.
            assert (a["gen_ai.commitment.type"], a["gen_ai.commitment.strength"]) == (t["type"], t["strength"])
            # SPEC v2.3 rule 6: explicit with no decision link is a valid commitment.
            assert "gen_ai.authorization.decision.id" not in a


def test_base_scenarios_carry_no_decision_link(s1, s2, s4):
    # Only scenario 3 (depends on #844) carries gen_ai.authorization.decision.id.
    for out in (s1.run(), s1.run(with_ids=False), s2.run(), s4.run()):
        assert all("gen_ai.authorization.decision.id" not in r["attributes"] for r in out["records"])


def test_every_scenario_names_its_producer_on_the_resource(s1, s2, s3, s4):
    from commitment_examples.summarise import producer_of
    for out in (s1.run(), s1.run(with_ids=False), s2.run(), s3.run(), s4.run()):
        for r in out["records"]:
            assert producer_of(r) == ("shop", "support-agent")
        for sp in out["spans"]:
            assert sp["resource"]["attributes"]["service.name"] == "support-agent"


def test_summary_never_claims_unchanged_terms(s1):
    # SPEC v2.3 rule 2: a repeated ID asserts identity only.
    s = summarise(s1.run()["records"])
    assert not any("unchanged" in k or "same_terms" in k for k in s)


def test_s1_wednesday_not_merged_although_metadata_matches(s1):
    mon, _, wed = [e["attributes"] for e in commitment_events(s1.run())]
    same = ["gen_ai.commitment.due_time", "gen_ai.commitment.recipient.reference", "gen_ai.conversation.id"]
    assert all(mon[k] == wed[k] for k in same)
    assert mon["gen_ai.commitment.id"] != wed["gen_ai.commitment.id"]


def test_s1_variant_without_ids_is_unknown(s1):
    s = summarise(s1.run(with_ids=False)["records"])
    assert s["events"] == 3 and s["message_references"] == 3
    assert s["distinct_commitment_ids"] == 0
    # SPEC v2.3 section 6: 0 known commitments plus 3 events of unknown
    # relationship; not 1, 2 or 3 commitments.
    assert s["known_commitments"] == 0 and s["events_of_unknown_relationship"] == 3
    assert s["summary"] == "0 known commitments plus 3 events of unknown relationship"


def test_s2_two_commitments_without_ids_not_merged(s2):
    out = s2.run()
    s = summarise(out["records"])
    assert s["events"] == 2 and s["message_references"] == 2
    assert s["known_commitments"] == 0 and s["events_of_unknown_relationship"] == 2
    assert all("gen_ai.commitment.id" not in e["attributes"] for e in commitment_events(out))


def test_mixed_identified_and_unidentified_reported_separately():
    # Existing synthetic check, updated to SPEC v2.3 rule 4 (was: total unknown).
    res = {"attributes": {"service.namespace": "shop", "service.name": "support-agent"}}
    recs = [
        {"event_name": "gen_ai.commitment", "resource": res,
         "attributes": {"gen_ai.commitment.id": "C1", "gen_ai.commitment.message.id": "m1"}},
        {"event_name": "gen_ai.commitment", "resource": res, "attributes": {"gen_ai.commitment.message.id": "m2"}},
        {"event_name": "gen_ai.authorization.decision", "resource": res, "attributes": {}},
    ]
    s = summarise(recs)
    assert s["events"] == 2 and s["distinct_commitment_ids"] == 1
    assert s["known_commitments"] == 1 and s["events_of_unknown_relationship"] == 1


def test_id_without_identifiable_producer_does_not_establish_identity():
    # SPEC v2.3 rule 3: when the producer cannot be identified, the ID alone does
    # not establish identity across events. Missing service.name and the SDK
    # default unknown_service both count as unidentifiable.
    recs = [
        {"event_name": "gen_ai.commitment", "attributes": {"gen_ai.commitment.id": "C1"}},
        {"event_name": "gen_ai.commitment", "resource": {"attributes": {"service.name": "unknown_service:python3"}},
         "attributes": {"gen_ai.commitment.id": "C1"}},
    ]
    s = summarise(recs)
    assert s["events_without_producer"] == 2 and s["distinct_commitment_ids"] == 0
    assert s["known_commitments"] == 0 and s["events_of_unknown_relationship"] == 2


def test_producer_is_namespace_plus_name():
    from commitment_examples.summarise import producer_of
    assert producer_of({"resource": {"attributes": {"service.name": "a"}}}) == (None, "a")
    assert producer_of({"resource": {"attributes": {"service.namespace": "shop", "service.name": "a"}}}) == ("shop", "a")
    assert producer_of({"resource": {"attributes": {"service.namespace": "shop"}}}) is None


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
    assert s["events"] == 1 and s["known_commitments"] == 1 and s["events_of_unknown_relationship"] == 0


def _t(iso):
    from datetime import datetime
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def test_events_correlated_to_invoke_agent_span_and_inside_its_window(s1, s2, s3, s4):
    for out in (s1.run(), s1.run(with_ids=False), s2.run(), s3.run(), s4.run()):
        agents = {sp["context"]["span_id"]: sp for sp in out["spans"] if sp["name"].startswith("invoke_agent")}
        assert out["records"]
        for r in out["records"]:
            sp = agents.get(r["span_id"])
            assert sp is not None, r["event_name"]
            assert r["trace_id"] == sp["context"]["trace_id"]
            assert sp["attributes"]["gen_ai.operation.name"] == "invoke_agent"
            assert _t(sp["start_time"]) <= _t(r["timestamp"]) <= _t(sp["end_time"]), r["event_name"]


def test_child_spans_inside_parent_window(s3):
    spans = {sp["context"]["span_id"]: sp for sp in s3.run()["spans"]}
    children = [sp for sp in spans.values() if sp["parent_id"]]
    assert children
    for c in children:
        parent = spans[c["parent_id"]]
        assert _t(parent["start_time"]) <= _t(c["start_time"]) <= _t(c["end_time"]) <= _t(parent["end_time"])


def test_due_time_exported_exactly_as_stated(s1, s2, s3, s4):
    # SPEC v2.3 rule 10: no more precise than stated; a date stays a date.
    for out, turns in ((s1.run(), turns_of(s1)), (s2.run(), turns_of(s2)), (s3.run(), turns_of(s3)),
                       (s4.run(), turns_of(s4))):
        got = [e["attributes"]["gen_ai.commitment.due_time"] for e in commitment_events(out)]
        assert got == [t["due_time"] for t in turns]
    assert all(len(e["attributes"]["gen_ai.commitment.due_time"]) == 10 for e in commitment_events(s1.run()))


def test_due_time_absent_when_none_stated():
    from commitment_examples.telemetry import emit_commitment, invoke_agent, pipeline
    with pipeline() as p:
        with invoke_agent(p, agent_name="a", agent_id=None, conversation_id="c", at="2026-12-14T10:00:00-05:00"):
            emit_commitment(p, {"id": "C9"}, at="2026-12-14T10:00:01-05:00", message_id="msg-9")
        recs = p.exported_records()
    assert "gen_ai.commitment.due_time" not in recs[0]["attributes"]


def test_emitter_rejects_invalid_due_time():
    import pytest
    from commitment_examples.telemetry import emit_commitment, pipeline
    with pipeline() as p:
        for bad in ("Friday", "2026-02-30", "2026-12-18T17:00:00"):
            with pytest.raises(ValueError):
                emit_commitment(p, {"due_time": bad}, at="2026-12-14T10:00:00-05:00")
        assert p.exported_records() == []


def test_emitter_rejects_strength_outside_enum():
    import pytest
    from commitment_examples.telemetry import emit_commitment, pipeline
    with pipeline() as p:
        for bad in ("firm", "Explicit", ""):
            with pytest.raises(ValueError):
                emit_commitment(p, {"strength": bad}, at="2026-12-14T10:00:00-05:00")
        assert p.exported_records() == []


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
    assert summarise(_records(buf.getvalue().splitlines()))["known_commitments"] == 2


def test_emitter_takes_type_and_strength_only_from_the_record():
    # SPEC v2.3 rule 11: no per-call parameter for commitment fields, so they
    # cannot be a constant at the point of emission.
    import inspect
    from commitment_examples.telemetry import emit_commitment
    params = set(inspect.signature(emit_commitment).parameters)
    assert "record" in params
    assert not params & {"commitment_id", "commitment_type", "strength", "due_time", "description",
                         "supersedes_message_id", "supersedes_id"}


def test_emitter_rejects_supersession_misuse():
    # SPEC v2.3 rule 2: supersession fields only on a record with an ID, and
    # supersedes.id differs from the event's own ID (a revision omits it).
    import pytest
    from commitment_examples.telemetry import emit_commitment, pipeline
    with pipeline() as p:
        for bad in ({"supersedes_id": "C2"},
                    {"supersedes_message_id": "msg-1"},
                    {"id": "C1", "supersedes_message_id": "msg-1", "supersedes_id": "C1"},
                    {"id": "C1", "supersedes_id": "C1"}):
            with pytest.raises(ValueError):
                emit_commitment(p, bad, at="2026-12-14T10:00:00-05:00")
        assert p.exported_records() == []


def test_emitter_allows_supersedes_id_without_message_reference():
    # SPEC v2.3 rule 2: supersedes.id MAY be set alone (emitter validation only;
    # summary reading is in test_spec_variants.py, variant (c)).
    from commitment_examples.telemetry import emit_commitment, invoke_agent, pipeline
    with pipeline() as p:
        with invoke_agent(p, agent_name="a", agent_id=None, conversation_id="c", at="2026-12-14T10:00:00-05:00"):
            emit_commitment(p, {"id": "C3", "supersedes_id": "C2"}, at="2026-12-14T10:00:01-05:00")
        a = p.exported_records()[0]["attributes"]
    assert a["gen_ai.commitment.supersedes.id"] == "C2"
    assert "gen_ai.commitment.supersedes.message.id" not in a


def _emit_one(record):
    from commitment_examples.telemetry import emit_commitment, invoke_agent, pipeline
    with pipeline(service_namespace="shop", service_name="support-agent") as p:
        with invoke_agent(p, agent_name="a", agent_id=None, conversation_id="c", at="2026-12-14T10:00:00-05:00"):
            emit_commitment(p, record, at="2026-12-14T10:00:01-05:00", message_id="msg-9")
        return p.exported_records()[0]["attributes"]


def test_event_carries_the_records_type_and_strength_not_constants():
    # SPEC v2.3 rule 11: type and strength come from the record, not a constant
    # at the point of emission. Scenario 1 uses refund/explicit everywhere, so
    # other values are needed to tell "from the record" from a literal.
    for rec_type, rec_strength in (("callback", "conditional"), ("follow_up", "explicit"),
                                   ("refund", "conditional")):
        a = _emit_one({"id": "C7", "type": rec_type, "strength": rec_strength})
        assert a["gen_ai.commitment.type"] == rec_type
        assert a["gen_ai.commitment.strength"] == rec_strength


def test_record_without_type_or_strength_gives_event_without_them():
    # SPEC v2.3 rules 6 and 11: the emitter supplies no default. When the
    # record has no strength or type, the event omits the attribute.
    for record in ({"id": "C8"}, {"id": "C8", "type": None, "strength": None}, {}):
        a = _emit_one(record)
        assert "gen_ai.commitment.type" not in a
        assert "gen_ai.commitment.strength" not in a
    a = _emit_one({"id": "C8", "type": "callback"})
    assert a["gen_ai.commitment.type"] == "callback" and "gen_ai.commitment.strength" not in a
    a = _emit_one({"id": "C8", "strength": "conditional"})
    assert a["gen_ai.commitment.strength"] == "conditional" and "gen_ai.commitment.type" not in a


def test_scenarios_2_to_4_export_no_type_or_strength(s2, s3, s4):
    # Their records hold no type or strength, so their events carry none.
    for mod in (s2, s3, s4):
        assert all("type" not in r and "strength" not in r for r in mod.COMMITMENTS.values())
        for capture in (None, "EVENT_ONLY"):
            for e in commitment_events(mod.run(capture=capture)):
                assert "gen_ai.commitment.type" not in e["attributes"]
                assert "gen_ai.commitment.strength" not in e["attributes"]
