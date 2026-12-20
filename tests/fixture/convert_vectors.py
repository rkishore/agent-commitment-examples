"""Convert rajeshsoma-git's fixture vectors to SPEC v2.2 names.

Reads `vectors.json` from genai-commitment-correlation-fixture at commit
3dfc7be (Apache-2.0, see LICENSE in this folder) and writes `vectors.json` in
this folder. Only names and layout change; every event, value and expected
result is kept, including invalid inputs (blank and non-string IDs). The
mapping is documented in README.md in this folder.

Usage (from the repo root, with a checkout of the fixture repo):
    python tests/fixture/convert_vectors.py /path/to/fixture/vectors.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

SOURCE = {
    "repository": "https://github.com/rajeshsoma-git/genai-commitment-correlation-fixture",
    "commit": "3dfc7beab7d72dbd883d534b03667408284c4ba6",
    "file": "vectors.json",
    "licence": "Apache-2.0 (tests/fixture/LICENSE, copied unchanged from the source repository)",
    "author": "rajeshsoma-git",
    "modified": (
        "Converted by agent-commitment-examples: fixture field names renamed to provisional "
        "SPEC v2.2 names and resource attributes (see tests/fixture/README.md), events nested "
        "as an application commitment record plus per-message values, and expected-result keys "
        "renamed. Case names, values and expected results are unchanged."
    ),
}

# Fixture event field -> emitter record field (attribute in comment).
RECORD_FIELDS = {
    "commitment_id": "id",               # gen_ai.commitment.id
    "type": "type",                      # gen_ai.commitment.type
    "strength": "strength",              # gen_ai.commitment.strength
    "due": "due_time",                   # gen_ai.commitment.due_time
    "recipient_ref": "recipient_reference",  # gen_ai.commitment.recipient.reference
}
# Fixture event field -> per-message value passed at the emit call.
CALL_FIELDS = {
    "message_id": "message_id",          # gen_ai.commitment.message.id
    "decision_id": "decision_id",        # gen_ai.authorization.decision.id (depends on #844)
    "agent": "agent_id",                 # gen_ai.agent.id
}


def producer(scope):
    """producer_scope -> resource attributes. A null or blank scope gives no
    service.name (the SDK default `unknown_service` then applies)."""
    if isinstance(scope, str) and scope.strip():
        return {"service.name": scope}
    return None


def convert_event(e: dict) -> dict:
    unknown = set(e) - set(RECORD_FIELDS) - set(CALL_FIELDS) - {"producer_scope"}
    if unknown:
        raise ValueError(f"unmapped fixture fields: {sorted(unknown)}")
    out = {"resource": producer(e.get("producer_scope")), "record": {}}
    for src, dst in RECORD_FIELDS.items():
        if src in e:  # absent stays absent; null stays null
            out["record"][dst] = e[src]
    for src, dst in CALL_FIELDS.items():
        if src in e:
            out[dst] = e[src]
    return out


def convert_expected(x: dict) -> dict:
    return {
        "events": x["event_count"],
        "known_commitments": x["known_distinct_commitments"],
        "events_of_unknown_relationship": x["unknown_relationship_events"],
        "groups": [
            {"service.name": g["producer_scope"], "gen_ai.commitment.id": g["commitment_id"],
             "message_refs": g["message_refs"]}
            for g in x["groups"]
        ],
        # [service.name or null, gen_ai.commitment.message.id]
        "unresolved_message_refs": x["unresolved_message_refs"],
    }


def main(path: str) -> None:
    vectors = json.loads(Path(path).read_text())
    cases = [
        {"name": c["name"], "fixture_index": i,
         "events": [convert_event(e) for e in c["events"]],
         "expected": convert_expected(c["expected"])}
        for i, c in enumerate(vectors)
    ]
    out = Path(__file__).with_name("vectors.json")
    out.write_text(json.dumps({"_source": SOURCE, "cases": cases}, indent=2) + "\n")
    print(f"wrote {len(cases)} cases to {out}")


if __name__ == "__main__":
    main(sys.argv[1])
