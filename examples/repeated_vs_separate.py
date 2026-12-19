"""Scenario 1: a repeated commitment vs a separate one.

Based on rajeshsoma-git's synthetic case in issue #866. Self-contained here;
to be aligned with his fixture if he publishes one. Prototype example only.

Mon: the agent commits to refund order A by Friday          -> C1
Tue: the agent repeats that same commitment                 -> C1 again
Wed: the agent commits to refund order B, same amount/date  -> C2

Expected: 3 message references, 2 commitment IDs.
Variant (--no-ids): the producer has no IDs, so the same 3 events carry no
`gen_ai.commitment.id` and the relationship between them is "unknown".

The turns below are hard-coded: the application already knows which turns
hold a commitment. MESSAGES is the application's own message store (what the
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

ORDERS = {"A": {"amount": "150"}, "B": {"amount": "150"}}

PROMISE = "I'll refund your $150 by Friday."
MESSAGES = {
    "msg-mon": {"text": PROMISE, "order": "A"},
    "msg-tue": {"text": PROMISE, "order": "A"},
    "msg-wed": {"text": PROMISE, "order": "B"},
}

TURNS = [
    {"at": "2026-12-14T10:00:00-05:00", "commitment_id": "C1", "message_id": "msg-mon",
     "response_id": "resp-mon", "due_time": "2026-12-18",
     "description": "refund $150 for order A"},
    {"at": "2026-12-15T09:30:00-05:00", "commitment_id": "C1", "message_id": "msg-tue",
     "response_id": "resp-tue", "due_time": "2026-12-18",
     "description": "refund $150 for order A"},
    {"at": "2026-12-16T14:15:00-05:00", "commitment_id": "C2", "message_id": "msg-wed",
     "response_id": "resp-wed", "due_time": "2026-12-18",
     "description": "refund $150 for order B"},
]
for _t in TURNS:
    _t["text"] = MESSAGES[_t["message_id"]]["text"]


def run(with_ids: bool = True, capture: str | None = None, echo=None) -> dict:
    with pipeline(capture=capture, echo=echo) as p:
        if echo:
            print_header(f"scenario 1: repeated vs separate ({'with' if with_ids else 'no'} IDs)", p, echo)
        for t in TURNS:
            with invoke_agent(p, agent_name=AGENT, agent_id=None, conversation_id=CONVERSATION, at=t["at"]):
                emit_commitment(
                    p,
                    at=t["at"],
                    commitment_id=t["commitment_id"] if with_ids else None,
                    due_time=t["due_time"],
                    recipient_reference=RECIPIENT,
                    message_id=t["message_id"],
                    description=t["description"],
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
