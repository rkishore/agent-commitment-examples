"""A tiny reader of exported `gen_ai.commitment` records.

It reads telemetry that was already emitted. It does not look at messages and
does not decide whether anything is a commitment.

Reading rules (SPEC v2.3.2 section 4, rules 2-4; docs/SPEC.md):
- Identity is always (`service.namespace` when set, `service.name`,
  `gen_ai.commitment.id`) (rule 3), taken from each record's resource
  attributes. Events with the same ID from different producers are different
  commitments.
- A default `service.name` (`unknown_service` or `unknown_service:<process>`)
  does not identify a producer, and neither does a missing, non-string, empty
  or whitespace-only one (rule 3). Such events are read as events without an
  ID.
- An identifier attribute (`gen_ai.commitment.id`, `message.id`,
  `supersedes.id`, `supersedes.message.id`) whose value is not a string, is
  empty or is whitespace-only is read as absent (rule 4). A supersession
  reference with such a value asserts nothing: the event replaces nothing.
  Identifiers are compared exactly as recorded, without trimming, case folding
  or other normalization.
- A missing ID may be legitimate; a malformed one is a producer error (SPEC
  v2.3.2 rule 4). `malformed_id_events` counts events whose
  `gen_ai.commitment.id` attribute is present but not an identifier. Those
  events are still read as events without an ID, so the count changes no other
  field or grouping. Only `gen_ai.commitment.id` is counted, not the message ID
  or supersession attributes. `missing_id_events` counts events with no
  `gen_ai.commitment.id` attribute at all, so `missing_id_events` +
  `malformed_id_events` == `events_without_id`.
- Events without `gen_ai.commitment.id` carry no identity (rule 4). They are
  never merged, and identity is never inferred from description, due time,
  amount, type or recipient. Mixed input is reported as "N known commitments
  plus M events of unknown relationship": events with an ID are counted as
  known commitments by producer-scoped identity, and each event without one is
  reported separately, not added to the known count. There is no single total.
- A repeated ID asserts identity only (rule 2). The reader counts commitments;
  it says nothing about whether their terms changed, and never reports a
  repeat as "unchanged". Each event's own attributes hold the terms as stated
  in its message.
- Supersession (rule 2) is read only from events that carry
  `gen_ai.commitment.id` and come from an identifiable producer; elsewhere it
  asserts nothing. A revision (`supersedes.message.id` with the same ID)
  changes no count. A replacement under a new ID sets `supersedes.id`:
  - with `supersedes.message.id`, the pair names the one earlier event of the
    same producer with that message ID and commitment ID. The conversation is
    compared only when both events carry `gen_ai.conversation.id`. A pair that
    does not resolve changes no count;
  - alone, it names the replaced commitment of the same producer.
  A replaced commitment is superseded by its replacement and the two are not
  counted separately. Resolution does not depend on arrival order.
- Message references are counted per producer (`gen_ai.commitment.message.id`
  is unique within the producer, rule 3).

Usage: python -m commitment_examples.summarise < records.jsonl
"""

from __future__ import annotations

import json
import sys
from typing import Iterable

from .telemetry import (
    COMMITMENT_EVENT, COMMITMENT_ID, COMMITMENT_MESSAGE_ID, COMMITMENT_SUPERSEDES_ID,
    COMMITMENT_SUPERSEDES_MESSAGE_ID, CONVERSATION_ID, SERVICE_NAME, SERVICE_NAMESPACE,
    is_identifier,
)


def ident(attrs: dict, key: str) -> str | None:
    """The identifier in `key`, or None if absent or not an identifier (rule 4)."""
    value = attrs.get(key)
    return value if is_identifier(value) else None


def producer_of(record: dict) -> tuple[str | None, str] | None:
    """(service.namespace or None, service.name), or None if unidentifiable."""
    res = (record.get("resource") or {}).get("attributes") or {}
    name = res.get(SERVICE_NAME)
    # A missing, non-string, empty or whitespace-only name does not identify a
    # producer, nor do the SDK defaults (`unknown_service`,
    # `unknown_service:<process>`) (SPEC v2.3.2 rule 3). A blank namespace is
    # read as not set (SPEC v2.3.1 rule 3).
    if not is_identifier(name) or name == "unknown_service" or name.startswith("unknown_service:"):
        return None
    namespace = res.get(SERVICE_NAMESPACE)
    return (namespace if is_identifier(namespace) else None, name)


def summarise(records: Iterable[dict]) -> dict:
    events = [r for r in records if r.get("event_name") == COMMITMENT_EVENT]
    identities = set()
    message_refs = set()
    # (producer, message id, commitment id) -> conversation ids seen, for
    # resolving supersession pairs.
    statements: dict[tuple, set] = {}
    replacements = []
    without_id = 0
    without_producer = 0
    malformed_id = 0
    missing_id = 0
    for e in events:
        a = e.get("attributes") or {}
        producer = producer_of(e)
        cid, msg_id = ident(a, COMMITMENT_ID), ident(a, COMMITMENT_MESSAGE_ID)
        if msg_id is not None:
            message_refs.add((producer, msg_id))
        if COMMITMENT_ID not in a:
            missing_id += 1  # no gen_ai.commitment.id attribute at all
        elif cid is None:
            # Present but not an identifier (rule 4); still read as no ID.
            # An attribute present with value null/None lands here, so this
            # prototype counts it as malformed. Whether null is missing or
            # malformed is an open question (SPEC v2.3.3 open question Q16), not a
            # spec rule.
            malformed_id += 1
        if cid is None:
            without_id += 1
            continue
        if producer is None:
            without_producer += 1
            continue
        identities.add((producer, cid))
        if msg_id is not None:
            statements.setdefault((producer, msg_id, cid), set()).add(a.get(CONVERSATION_ID))
        old_id = ident(a, COMMITMENT_SUPERSEDES_ID)
        old_msg = a.get(COMMITMENT_SUPERSEDES_MESSAGE_ID)
        if old_msg is not None and not is_identifier(old_msg):
            continue  # a reference with a non-identifier value asserts nothing
        if old_id is not None and old_id != cid:
            replacements.append((producer, old_msg, old_id, a.get(CONVERSATION_ID)))
    replaced = set()
    for producer, msg, old_id, conv in replacements:
        if msg is None:
            resolved = True  # supersedes.id alone names the commitment
        else:
            convs = statements.get((producer, msg, old_id), set())
            resolved = any(conv is None or c is None or c == conv for c in convs)
        if resolved and (producer, old_id) in identities:
            replaced.add((producer, old_id))
    known = len(identities - replaced)
    unknown = without_id + without_producer
    return {
        "events": len(events),
        # Distinct (producer, gen_ai.commitment.message.id) pairs.
        "message_references": len(message_refs),
        # Distinct (producer, gen_ai.commitment.id) pairs.
        "distinct_commitment_ids": len(identities),
        # Distinct IDs that a resolved replacement (supersedes.id) names.
        "replaced_commitment_ids": len(replaced),
        "events_without_id": without_id,
        "events_without_producer": without_producer,
        # Known commitments: distinct IDs minus replaced ones.
        "known_commitments": known,
        # Events without an ID or identifiable producer; not added to the known
        # count and not merged (rule 4).
        "events_of_unknown_relationship": unknown,
        "summary": f"{known} known commitments plus {unknown} events of unknown relationship",
        # Events whose gen_ai.commitment.id is present but not an identifier (a
        # producer error, SPEC v2.3.2 rule 4). Already counted in
        # events_without_id; reported separately, changes no other field.
        "malformed_id_events": malformed_id,
        # Events with no gen_ai.commitment.id attribute at all. Already counted
        # in events_without_id (missing + malformed == events_without_id);
        # changes no other field.
        "missing_id_events": missing_id,
    }


def message_reference_groups(records: Iterable[dict]) -> dict:
    """Message references grouped by producer-scoped identity (rules 3-4).

    IDs that are not identifiers (rule 4) are read as absent. `groups` lists
    each (producer, `gen_ai.commitment.id`) with the
    `gen_ai.commitment.message.id` of every event that carries it, one entry per
    event (repeats are kept). `unresolved` lists (producer or None, message ID)
    for each event without an ID or identifiable producer, one entry per event,
    never merged. Supersession is not applied here; see `summarise`. Output is
    sorted, so it does not depend on arrival order.
    """
    groups: dict[tuple, list] = {}
    unresolved = []
    for e in records:
        if e.get("event_name") != COMMITMENT_EVENT:
            continue
        a = e.get("attributes") or {}
        producer = producer_of(e)
        msg, cid = ident(a, COMMITMENT_MESSAGE_ID), ident(a, COMMITMENT_ID)
        if cid is None or producer is None:
            unresolved.append((producer, msg))
        else:
            groups.setdefault((producer, cid), []).append(msg)

    def pkey(producer):
        return (producer[0] or "", producer[1]) if producer else ("", "")

    return {
        "groups": [{"producer": p, "id": cid, "message_ids": sorted(m, key=lambda x: x or "")}
                   for (p, cid), m in sorted(groups.items(), key=lambda kv: (pkey(kv[0][0]), str(kv[0][1])))],
        "unresolved": sorted(unresolved, key=lambda u: (u[0] is not None, pkey(u[0]), u[1] or "")),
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
