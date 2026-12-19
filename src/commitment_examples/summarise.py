"""A tiny reader of exported `gen_ai.commitment` records.

It reads telemetry that was already emitted. It does not look at messages and
does not decide whether anything is a commitment.

Reading rules (SPEC.md section 4 rules 1-2):
- Events with the same `gen_ai.commitment.id` are one commitment.
- Events without `gen_ai.commitment.id` carry no identity. They are never
  merged, and nothing else (description, due time, recipient) is used to
  infer identity. Their relationship to each other and to identified
  commitments is "unknown", so the total commitment count is unknown too.

Usage: python -m commitment_examples.summarise < records.jsonl
"""

from __future__ import annotations

import json
import sys
from typing import Iterable

from .telemetry import COMMITMENT_EVENT, COMMITMENT_ID, COMMITMENT_MESSAGE_ID


def summarise(records: Iterable[dict]) -> dict:
    events = [r for r in records if r.get("event_name") == COMMITMENT_EVENT]
    attrs = [e.get("attributes") or {} for e in events]
    ids = {a[COMMITMENT_ID] for a in attrs if COMMITMENT_ID in a}
    without_id = sum(1 for a in attrs if COMMITMENT_ID not in a)
    return {
        "events": len(events),
        "message_references": len({a[COMMITMENT_MESSAGE_ID] for a in attrs if COMMITMENT_MESSAGE_ID in a}),
        "distinct_commitment_ids": len(ids),
        "events_without_id": without_id,
        # Only a known number when every event carries an ID.
        "commitments": len(ids) if without_id == 0 else None,
        "relationship_without_id": "unknown" if without_id else None,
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
