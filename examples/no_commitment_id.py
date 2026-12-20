"""Scenario 2: two commitments, no commitment IDs.

The producer assigns no identifiers. Two different turns each state a
commitment. The output must not merge them: with no
`gen_ai.commitment.id`, their relationship is "unknown" (SPEC v2 rule 4).
Prototype example only.
"""

import json
import sys

from commitment_examples.summarise import summarise
from commitment_examples.telemetry import emit_commitment, invoke_agent, pipeline, print_header

CONVERSATION = "conv-2"
RECIPIENT = "cust-456"
AGENT = "support-agent"
SERVICE_NAMESPACE = "shop"  # producer that scopes commitment IDs (SPEC v2 rule 3)
SERVICE_NAME = "support-agent"

TURNS = [
    {"at": "2026-12-14T11:00:00-05:00", "message_id": "msg-201", "response_id": "resp-201",
     "due_time": "2026-12-17", "description": "call back about the replacement",
     "text": "I'll call you back about the replacement by Thursday."},
    {"at": "2026-12-14T11:05:00-05:00", "message_id": "msg-202", "response_id": "resp-202",
     "due_time": "2026-12-17", "description": "email the return label",
     "text": "And I'll email you a return label by Thursday too."},
]


def run(capture: str | None = None, echo=None) -> dict:
    with pipeline(capture=capture, echo=echo,
                  service_namespace=SERVICE_NAMESPACE, service_name=SERVICE_NAME) as p:
        if echo:
            print_header("scenario 2: no commitment ID", p, echo)
        for t in TURNS:
            with invoke_agent(p, agent_name=AGENT, agent_id=None, conversation_id=CONVERSATION, at=t["at"]):
                emit_commitment(
                    p,
                    at=t["at"],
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
    out = run(echo=sys.stdout)
    print("# summary")
    print(json.dumps(summarise(out["records"]), indent=2))
