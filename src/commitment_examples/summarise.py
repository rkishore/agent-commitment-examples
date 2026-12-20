"""A tiny reader of exported `gen_ai.commitment` records.

It reads telemetry that was already emitted. It does not look at messages and
does not decide whether anything is a commitment.

Reading rules (SPEC v2 section 4, rules 2-4):
- Identity is the pair (producer, `gen_ai.commitment.id`) (rule 3). The
  producer comes from the record's resource attributes: `service.namespace`
  (when set) and `service.name`. Events with the same ID from different
  producers are different commitments.
- When the producer cannot be identified (no `service.name`, or the SDK
  default `unknown_service...`), the ID alone does not establish identity
  across events (rule 3). Such events are treated like events without an ID.
- Events without `gen_ai.commitment.id` carry no identity (rule 4). They are
  never merged, and nothing else (description, due time, type, recipient) is
  used to infer identity. Their relationship to each other and to identified
  commitments is "unknown", so the total commitment count is unknown too.
- A repeated ID asserts identity only (rule 2). The reader counts commitments;
  it says nothing about whether their terms changed, and never reports a
  repeat as "unchanged". Each event's own attributes hold the terms as stated
  in its message.

Usage: python -m commitment_examples.summarise < records.jsonl
"""

from __future__ import annotations

import json
import sys
from typing import Iterable

from .telemetry import (
    COMMITMENT_EVENT, COMMITMENT_ID, COMMITMENT_MESSAGE_ID, SERVICE_NAME, SERVICE_NAMESPACE,
)


def producer_of(record: dict) -> tuple[str | None, str] | None:
    """(service.namespace or None, service.name), or None if unidentifiable."""
    res = (record.get("resource") or {}).get("attributes") or {}
    name = res.get(SERVICE_NAME)
    if not name or str(name).startswith("unknown_service"):
        return None
    return (res.get(SERVICE_NAMESPACE) or None, name)


def summarise(records: Iterable[dict]) -> dict:
    events = [r for r in records if r.get("event_name") == COMMITMENT_EVENT]
    attrs = [e.get("attributes") or {} for e in events]
    identities = set()
    without_id = 0
    without_producer = 0
    for e, a in zip(events, attrs):
        if COMMITMENT_ID not in a:
            without_id += 1
            continue
        producer = producer_of(e)
        if producer is None:
            without_producer += 1
            continue
        identities.add((producer, a[COMMITMENT_ID]))
    unidentified = without_id + without_producer
    return {
        "events": len(events),
        "message_references": len({a[COMMITMENT_MESSAGE_ID] for a in attrs if COMMITMENT_MESSAGE_ID in a}),
        # Distinct (producer, gen_ai.commitment.id) pairs.
        "distinct_commitment_ids": len(identities),
        "events_without_id": without_id,
        "events_without_producer": without_producer,
        # Only a known number when every event has an ID and an identifiable producer.
        "commitments": len(identities) if unidentified == 0 else None,
        "relationship_without_id": "unknown" if unidentified else None,
    }


def _records(lines: Iterable[str]) -> list[dict]:
    out = []
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue  # comment and summary lines from the scenario scripts
        if isinstance(r, dict) and "event_name" in r:
            out.append(r)
    return out


def main() -> None:
    records = _records(sys.stdin)
    print(json.dumps(summarise(records), indent=2))


if __name__ == "__main__":
    main()
