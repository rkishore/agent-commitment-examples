"""A tiny reader of exported `gen_ai.commitment` records.

It reads telemetry that was already emitted. It does not look at messages and
does not decide whether anything is a commitment.

Reading rules (SPEC v2.1 section 4, rules 2-4; docs/SPEC.md):
- Identity is always (`service.namespace` if set, `service.name`,
  `gen_ai.commitment.id`) (rule 3), taken from each record's resource
  attributes. Events with the same ID from different producers are different
  commitments.
- A default `service.name` (`unknown_service` or `unknown_service:<process>`)
  does not identify a producer, and neither does a missing one (rule 3). IDs
  from such events are not used for identity; the events are treated like
  events without an ID.
- Events without `gen_ai.commitment.id` carry no identity (rule 4). They are
  never merged, and nothing else (description, due time, type, recipient) is
  used to infer identity. Their relationship to each other and to identified
  commitments is "unknown", so the total commitment count is unknown too.
- A repeated ID asserts identity only (rule 2). The reader counts commitments;
  it says nothing about whether their terms changed, and never reports a
  repeat as "unchanged". Each event's own attributes hold the terms as stated
  in its message.
- Replacement under a new ID (rule 2): an event with both
  `gen_ai.commitment.supersedes.message.id` and `gen_ai.commitment.supersedes.id`
  names the one earlier event with that message ID and commitment ID, within
  the same producer and, when `gen_ai.conversation.id` is set, the same
  conversation. When that event is found, the replaced ID is still a distinct
  ID but is not counted as a current commitment. A reference that does not
  resolve changes no count. A revision (`supersedes.message.id` with the same
  ID) changes no count either.

Usage: python -m commitment_examples.summarise < records.jsonl
"""

from __future__ import annotations

import json
import sys
from typing import Iterable

from .telemetry import (
    COMMITMENT_EVENT, COMMITMENT_ID, COMMITMENT_MESSAGE_ID, COMMITMENT_SUPERSEDES_ID,
    COMMITMENT_SUPERSEDES_MESSAGE_ID, CONVERSATION_ID, SERVICE_NAME, SERVICE_NAMESPACE,
)


def producer_of(record: dict) -> tuple[str | None, str] | None:
    """(service.namespace or None, service.name), or None if unidentifiable."""
    res = (record.get("resource") or {}).get("attributes") or {}
    name = res.get(SERVICE_NAME)
    # SDK default names (`unknown_service`, `unknown_service:<process>`) do
    # not identify a producer (SPEC v2.1 rule 3).
    if not name or name == "unknown_service" or str(name).startswith("unknown_service:"):
        return None
    return (res.get(SERVICE_NAMESPACE) or None, name)


def summarise(records: Iterable[dict]) -> dict:
    events = [r for r in records if r.get("event_name") == COMMITMENT_EVENT]
    attrs = [e.get("attributes") or {} for e in events]
    identities = set()
    # (producer, message id, commitment id) -> conversation ids seen, for
    # resolving supersession references.
    statements: dict[tuple, set] = {}
    replacements = []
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
        if COMMITMENT_MESSAGE_ID in a:
            key = (producer, a[COMMITMENT_MESSAGE_ID], a[COMMITMENT_ID])
            statements.setdefault(key, set()).add(a.get(CONVERSATION_ID))
        if COMMITMENT_SUPERSEDES_ID in a and COMMITMENT_SUPERSEDES_MESSAGE_ID in a:
            replacements.append((producer, a[COMMITMENT_SUPERSEDES_MESSAGE_ID],
                                 a[COMMITMENT_SUPERSEDES_ID], a.get(CONVERSATION_ID)))
    replaced = set()
    for producer, msg, old_id, conv in replacements:
        convs = statements.get((producer, msg, old_id))
        if convs and (conv is None or conv in convs):
            replaced.add((producer, old_id))
    current = identities - replaced
    unidentified = without_id + without_producer
    return {
        "events": len(events),
        "message_references": len({a[COMMITMENT_MESSAGE_ID] for a in attrs if COMMITMENT_MESSAGE_ID in a}),
        # Distinct (producer, gen_ai.commitment.id) pairs.
        "distinct_commitment_ids": len(identities),
        # Distinct IDs that a resolved replacement (supersedes.id) names.
        "replaced_commitment_ids": len(replaced),
        "events_without_id": without_id,
        "events_without_producer": without_producer,
        # Current commitments: distinct IDs minus replaced ones. Only a known
        # number when every event has an ID and an identifiable producer.
        "commitments": len(current) if unidentified == 0 else None,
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
