"""Scenario 4: metadata only (the default).

Content capture is off (OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT unset or
NO_CONTENT). The application supplies a description, but the emitter drops it,
so the output holds IDs, the due date and references only: no free text.
The description and other commitment fields come from the application's
commitment record (COMMITMENTS; SPEC v2.3 rule 11).
Run with OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT=EVENT_ONLY to see the
description appear. Prototype example only.
"""

import json
import sys

from commitment_examples.summarise import summarise
from commitment_examples.telemetry import emit_commitment, invoke_agent, pipeline, print_header

CONVERSATION = "conv-4"
RECIPIENT = "cust-321"
AGENT = "support-agent"
SERVICE_NAMESPACE = "shop"  # producer that scopes commitment IDs (SPEC v2.3 rule 3)
SERVICE_NAME = "support-agent"

COMMITMENTS = {
    "charger": {"id": "C4", "due_time": "2026-12-21", "recipient_reference": RECIPIENT,
                "description": "send a replacement charger to the customer's home address"},
}

TURNS = [{"at": "2026-12-15T16:00:00-05:00", "commitment": "charger", "message_id": "msg-401",
          "response_id": "resp-401",
          "text": "I'll ship a replacement charger to your home on Elm Street by Monday."}]


def run(capture: str | None = None, echo=None) -> dict:
    with pipeline(capture=capture, echo=echo,
                  service_namespace=SERVICE_NAMESPACE, service_name=SERVICE_NAME) as p:
        if echo:
            print_header("scenario 4: metadata only", p, echo)
        t = TURNS[0]
        with invoke_agent(p, agent_name=AGENT, agent_id=None, conversation_id=CONVERSATION, at=t["at"]):
            emit_commitment(
                p,
                COMMITMENTS[t["commitment"]],
                at=t["at"],
                message_id=t["message_id"],
                response_id=t["response_id"],
                conversation_id=CONVERSATION,
                agent_name=AGENT,
            )
        return {"records": p.exported_records(), "spans": p.exported_spans(), "text": p.exported_text()}


if __name__ == "__main__":
    out = run(echo=sys.stdout)
    print("# summary")
    print(json.dumps(summarise(out["records"]), indent=2))
