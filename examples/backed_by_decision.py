"""Scenario 3: a commitment linked to an authorization decision.

DEPENDS ON #844; NOT PART OF THE BASE EVENT. The base `gen_ai.commitment`
event (SPEC v2) does not reference `gen_ai.authorization.decision.id`; SPEC v2
section 5.3 adds that link only once PR #844 merges. This script demonstrates
the optional link against #844's draft names (branch pr-844, 5955a9b). The
other scenarios do not use it, and a commitment without a decision ID is not
unauthorized or denied: absence is not evidence either way.

One invoke_agent trace holds:
  1. the #844 `gen_ai.authorization.decision` event for the refund tool call,
  2. the execute_tool span carrying `gen_ai.authorization.decision.id`
     (where #844 puts it on spans),
  3. the `gen_ai.commitment` event for the message that tells the user the
     refund will be issued, carrying the same `gen_ai.authorization.decision.id`.

The decision ID joins the commitment to the decision; the outcome comes from
the decision event, not from the commitment. A decision ID never splits or
merges commitments. The due time here is stated with
a time of day, so it is a date-time with a UTC offset. Prototype example only.
"""

import json
import sys

from opentelemetry import trace

from commitment_examples.summarise import summarise
from commitment_examples.telemetry import (
    AUTHORIZATION_DECISION_ID, OPERATION_NAME, TOOL_CALL_ID, TOOL_NAME,
    emit_authorization_decision, emit_commitment, invoke_agent, ns, pipeline, print_header,
)

CONVERSATION = "conv-3"
RECIPIENT = "cust-789"
AGENT = "support-agent"
AGENT_ID = "asst-support-1"
SERVICE_NAMESPACE = "shop"  # producer that scopes commitment IDs (SPEC v2 rule 3)
SERVICE_NAME = "support-agent"
DECISION_ID = "decision_01J4Z8K2M9X7Q3W5E6R7T8Y9U0"  # example value from #844's registry
TOOL = "issue_refund"
TOOL_CALL = "call-301"

TURN = {"at": "2026-12-18T10:00:05-05:00", "commitment_id": "C3", "message_id": "msg-301",
        "response_id": "resp-301", "due_time": "2026-12-18T17:00:00-05:00",
        "description": "refund $80 for order C",
        "text": "Your $80 refund for order C will be issued by 5pm Eastern today."}


def run(capture: str | None = None, echo=None) -> dict:
    with pipeline(capture=capture, echo=echo,
                  service_namespace=SERVICE_NAMESPACE, service_name=SERVICE_NAME) as p:
        if echo:
            print_header("scenario 3: optional decision link (depends on #844; not part of the base event)", p, echo)
        with invoke_agent(p, agent_name=AGENT, agent_id=AGENT_ID, conversation_id=CONVERSATION,
                          at="2026-12-18T10:00:00-05:00", end="2026-12-18T10:00:06-05:00"):
            emit_authorization_decision(
                p, at="2026-12-18T10:00:01-05:00", decision_id=DECISION_ID, outcome="approved",
                tool_name=TOOL, decider_type="human", tool_call_id=TOOL_CALL,
            )
            tool_span = p.tracer.start_span(
                f"execute_tool {TOOL}", start_time=ns("2026-12-18T10:00:02-05:00"),
                attributes={OPERATION_NAME: "execute_tool", TOOL_NAME: TOOL, TOOL_CALL_ID: TOOL_CALL,
                            AUTHORIZATION_DECISION_ID: DECISION_ID},
            )
            tool_span.end(end_time=ns("2026-12-18T10:00:03-05:00"))
            emit_commitment(
                p,
                at=TURN["at"],
                commitment_id=TURN["commitment_id"],
                due_time=TURN["due_time"],
                recipient_reference=RECIPIENT,
                message_id=TURN["message_id"],
                description=TURN["description"],
                decision_id=DECISION_ID,  # optional extra; depends on #844 (SPEC v2 section 5.3)
                response_id=TURN["response_id"],
                conversation_id=CONVERSATION,
                agent_id=AGENT_ID,
                agent_name=AGENT,
            )
        return {"records": p.exported_records(), "spans": p.exported_spans(), "text": p.exported_text()}


if __name__ == "__main__":
    out = run(echo=sys.stdout)
    print("# summary")
    print(json.dumps(summarise(out["records"]), indent=2))
