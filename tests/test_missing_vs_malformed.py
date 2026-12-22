"""Missing versus malformed commitment IDs: rajeshsoma-git's nine-event case.

The case is from rajeshsoma-git's comment on #866:
https://github.com/open-telemetry/semantic-conventions-genai/issues/866#issuecomment-7932464450
One producer. Three events carry valid IDs ("C1", "C1", "C2"), two carry no
`gen_ai.commitment.id` attribute, and four carry one that is not an identifier
("", "  ", 17, true). Expected: missing_id_events 2, malformed_id_events 4 and
two commitment groups; the six missing or malformed events form no group.
He deliberately left null out of the case, and so does this test: how a null
value is counted is an open question, not a spec rule.

Events are written through the same export path as the adapted fixture
(`test_fixture_vectors.export`); the four malformed IDs, which the emitter
refuses, are logged as a non-conforming producer would write them.
"""

import pytest

from commitment_examples.summarise import message_reference_groups, summarise
from test_fixture_vectors import CASES, export

APP = {"service.name": "app-A"}
MISSING = object()
IDS = ["C1", "C1", "C2", MISSING, MISSING, "", "  ", 17, True]
EVENTS = [{"resource": APP, "message_id": f"m{i}",
           "record": {} if cid is MISSING else {"id": cid}}
          for i, cid in enumerate(IDS, 1)]


@pytest.mark.parametrize("order", ["given", "reversed"])
def test_rajeshsoma_missing_vs_malformed_case(order):
    events = EVENTS if order == "given" else list(reversed(EVENTS))
    records = export(events)
    assert sum("gen_ai.commitment.id" not in r["attributes"] for r in records) == 2
    s = summarise(records)
    assert s["missing_id_events"] == 2
    assert s["malformed_id_events"] == 4
    assert s["known_commitments"] == 2
    assert s["events_of_unknown_relationship"] == 6
    assert s["events_without_id"] == 6
    g = message_reference_groups(records)
    assert [(x["producer"], x["id"], x["message_ids"]) for x in g["groups"]] == [
        ((None, "app-A"), "C1", ["m1", "m2"]), ((None, "app-A"), "C2", ["m3"])]
    assert sorted(m for _, m in g["unresolved"]) == [f"m{i}" for i in range(4, 10)]


def test_rajeshsoma_case_same_result_in_reversed_order():
    forward, backward = export(EVENTS), export(list(reversed(EVENTS)))
    assert summarise(forward) == summarise(backward)
    assert message_reference_groups(forward) == message_reference_groups(backward)


@pytest.mark.parametrize("name", list(CASES))
def test_missing_plus_malformed_is_events_without_id(name):
    s = summarise(export(CASES[name]["events"]))
    assert s["missing_id_events"] + s["malformed_id_events"] == s["events_without_id"]
