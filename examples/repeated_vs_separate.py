"""Scenario 1: a repeated commitment vs a separate one.

The SPEC v2.2 section 6 reference scenario (docs/SPEC.md), based on rajeshsoma-git's
synthetic case in issue #866. Self-contained here; this script is not derived
from his fixture repo (tests/fixture/ adapts that). Prototype example only.

Mon: the agent commits to refund order A by Friday          -> C1
Tue: the agent repeats that same commitment                 -> C1 again
Wed: the agent commits to refund order B, same amount/date  -> C2

Every event carries `gen_ai.commitment.type` = `refund` and
`gen_ai.commitment.strength` = `explicit`, as in SPEC v2.2 section 6. There is
no authorization decision link: an explicit commitment with nothing behind it
is valid and worth recording (SPEC v2.2 rule 6). One producer
(`service.namespace` shop, `service.name` support-agent) scopes the IDs.

Expected: 3 message references, 2 known commitments (C1 counted once). The Tue
event repeats C1's ID; that asserts identity only, not that the terms are
unchanged (SPEC v2.2 rule 2). Each event carries the terms as stated in its own
message. Variant (--no-ids): the producer has no IDs, so the same 3 events
carry no `gen_ai.commitment.id`: 0 known commitments plus 3 events of unknown
relationship (SPEC v2.2 rule 4), not 1, 2 or 3 commitments.

The turns below are hard-coded: the application already knows which turns
hold a commitment. COMMITMENTS stands in for the application's own commitment
records: the commitment ID, type, strength, due time, recipient reference and
description are read from there by the emitter, never written at the emit call
(SPEC v2.2 rule 11). MESSAGES is the application's message store (what the
agent said) and ORDERS its order records. Neither is emitted; tests check that
no fragment of them appears in the output.

The agent's sentence is the same on Mon, Tue and Wed ("I'll refund your $150 by
Friday."). Which order it is about comes from the conversation and the order
records, not from the sentence. That is the case where matching on wording,
amount and due date goes wrong.
"""

import argparse
import json
import sys

from commitment_examples.summarise import summarise
from commitment_examples.telemetry import emit_commitment, invoke_agent, pipeline, print_header

CONVERSATION = "conv-1"
RECIPIENT = "cust-123"
AGENT = "support-agent"
SERVICE_NAMESPACE = "shop"  # producer that scopes commitment IDs (SPEC v2.2 rule 3)
SERVICE_NAME = "support-agent"

ORDERS = {"A": {"amount": "150"}, "B": {"amount": "150"}}

PROMISE = "I'll refund your $150 by Friday."
MESSAGES = {
    "msg-mon": {"text": PROMISE, "order": "A"},
    "msg-tue": {"text": PROMISE, "order": "A"},
    "msg-wed": {"text": PROMISE, "order": "B"},
}

# The application's commitment records, keyed by its own internal key. In the
# --no-ids variant the producer assigns no IDs, so "id" is left out.
COMMITMENTS = {
    "refund-A": {"id": "C1", "type": "refund", "strength": "explicit", "due_time": "2026-12-18",
                 "recipient_reference": RECIPIENT, "description": "refund $150 for order A"},
    "refund-B": {"id": "C2", "type": "refund", "strength": "explicit", "due_time": "2026-12-18",
                 "recipient_reference": RECIPIENT, "description": "refund $150 for order B"},
}

TURNS = [
    {"at": "2026-12-14T10:00:00-05:00", "commitment": "refund-A", "message_id": "msg-mon",
     "response_id": "resp-mon"},
    {"at": "2026-12-15T09:30:00-05:00", "commitment": "refund-A", "message_id": "msg-tue",
     "response_id": "resp-tue"},
    {"at": "2026-12-16T14:15:00-05:00", "commitment": "refund-B", "message_id": "msg-wed",
     "response_id": "resp-wed"},
]
for _t in TURNS:
    _t["text"] = MESSAGES[_t["message_id"]]["text"]


def records(with_ids: bool = True) -> dict:
    if with_ids:
        return COMMITMENTS
    return {k: {f: v for f, v in r.items() if f != "id"} for k, r in COMMITMENTS.items()}


def run(with_ids: bool = True, capture: str | None = None, echo=None) -> dict:
    with pipeline(capture=capture, echo=echo,
                  service_namespace=SERVICE_NAMESPACE, service_name=SERVICE_NAME) as p:
        if echo:
            print_header(f"scenario 1: repeated vs separate ({'with' if with_ids else 'no'} IDs)", p, echo)
        store = records(with_ids)
        for t in TURNS:
            with invoke_agent(p, agent_name=AGENT, agent_id=None, conversation_id=CONVERSATION, at=t["at"]):
                emit_commitment(
                    p,
                    store[t["commitment"]],
                    at=t["at"],
                    message_id=t["message_id"],
                    response_id=t["response_id"],
                    conversation_id=CONVERSATION,
                    agent_name=AGENT,
                )
        return {"records": p.exported_records(), "spans": p.exported_spans(), "text": p.exported_text()}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-ids", action="store_true", help="producer assigns no commitment IDs")
    args = ap.parse_args()
    out = run(with_ids=not args.no_ids, echo=sys.stdout)
    print("# summary")
    print(json.dumps(summarise(out["records"]), indent=2))
