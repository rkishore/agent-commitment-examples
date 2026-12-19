# agent-commitment-examples

Runnable examples of one idea. An AI agent tells a user that it will do something ("I'll refund $150 by Friday"). The application records that commitment as a telemetry event on the agent's turn, so it can be counted, listed, and traced back to the exact turn and message.

This is a prototype for [issue #866](https://github.com/open-telemetry/semantic-conventions-genai/issues/866) in the OpenTelemetry GenAI semantic conventions. It is a personal prototype. It is not an OpenTelemetry project and it is not endorsed by OpenTelemetry. Nothing here is an adopted convention. Every name is a provisional placeholder taken from a draft spec for #866 (`development` stability) and may change.

**Out of scope:** how a producer decides that a message holds a commitment, and whether a commitment was kept, fulfilled, cancelled or is overdue. There is no detector here. Each scenario script hard-codes which turns hold a commitment and calls the emitter for them.

## The shape

One log event, `gen_ai.commitment`, per commitment stated in an agent turn, new or repeated. It is correlated to the nearest enclosing `invoke_agent` span and timestamped when the message was produced. Severity INFO (9), no body; all data is in attributes.

| Attribute | Requirement level (provisional) |
|---|---|
| `gen_ai.commitment.id` | conditionally required: when the producer has assigned one |
| `gen_ai.commitment.due_time` | conditionally required: when the message states a due time |
| `gen_ai.commitment.recipient.reference` | recommended |
| `gen_ai.commitment.message.id` | conditionally required: if available |
| `gen_ai.commitment.description` | opt-in, gated by content capture |
| `gen_ai.authorization.decision.id` (from #844) | recommended: when the commitment relies on a decision whose id is available |
| `gen_ai.response.id` | recommended: when available |
| `gen_ai.conversation.id` | conditionally required: when available |
| `gen_ai.agent.id` | conditionally required: if applicable |
| `gen_ai.agent.name` | conditionally required: when available |

Rules the examples follow:

- A repeat of a commitment reuses its `gen_ai.commitment.id`. A new commitment gets a new one, even when its wording, amount and due time match an earlier one.
- Events without `gen_ai.commitment.id` carry no identity. They are not merged, and identity is not inferred from description, due time, amount or recipient. Their relationship is **unknown**.
- `gen_ai.commitment.due_time` is set only when a due time is stated, and is no more precise than stated: `2026-12-18` for "by Friday", `2026-12-18T17:00:00-05:00` for "by 5pm Eastern".
- IDs and the recipient reference carry no message text, amounts or direct personal identifiers.
- The event is correlation, not a durable record, and it does not mean the commitment was authorized or kept.

`schema/gen_ai.commitment.schema.json` is a provisional JSON Schema for the event's attributes object (not the full log record), with each attribute's requirement level in `x-requirement-level`. Attributes from other namespaces are allowed, as on any OpenTelemetry event. Within `gen_ai.commitment.*`, only the five listed names are accepted, so a misspelt commitment attribute fails validation. The `due_time` pattern checks shape and ranges. The emitter and tests also parse the value, which rejects impossible dates such as `2026-02-30`.

## Scenarios

- `examples/repeated_vs_separate.py`: Monday the agent commits to refund order A by Friday (C1), Tuesday it repeats that commitment (C1 again), Wednesday it commits to refund order B with the same amount and date (C2). The agent's sentence is the same each day ("I'll refund your $150 by Friday."). Which order it means comes from the conversation and the application's order records. Result: 3 message references, 2 commitment IDs. `--no-ids` runs the same turns without IDs. The result is 3 message references and an unknown relationship, not 1, 2 or 3 commitments.
- `examples/no_commitment_id.py`: two different commitments with no IDs. They are not merged, and the relationship is unknown.
- `examples/backed_by_decision.py`: a #844 `gen_ai.authorization.decision` event, an `execute_tool` span and a `gen_ai.commitment` event in one `invoke_agent` trace, joined by `gen_ai.authorization.decision.id`. The outcome is read from the decision event. The commitment does not repeat it.
- `examples/metadata_only.py`: content capture off (the default). The application supplies a description, the emitter drops it, and the output holds only IDs, the due date and references.

`src/commitment_examples/summarise.py` is a small reader of the exported records. It counts message references and distinct commitment IDs, and reports the relationship as "unknown" for events without an ID. It reads telemetry and does not look at messages.

## Content capture

`gen_ai.commitment.description` is recorded only when `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT` is `EVENT_ONLY` or `SPAN_AND_EVENT` (case-insensitive). These are the variable and values that the GenAI conventions define for content capture. The default and any other value (`NO_CONTENT`, `SPAN_ONLY`, unknown values) leave it out. The agent's message text is never emitted in any mode.

## Telemetry

The examples use the OpenTelemetry Python SDK. A `TracerProvider` records the `invoke_agent` and `execute_tool` spans. The Logs API (`Logger.emit(event_name=...)`) records the events, so the SDK stamps each event with its span's trace and span ids.

- **Export:** log records and spans go through the SDK's console exporters, one JSON object per line, and the scenario scripts print both. A span is printed when it ends, so it appears after the events inside it. The tests read these exported lines, not in-process objects. No collector or backend is needed.
- **Timing:** every event is timestamped inside its `invoke_agent` span's start and end, and child spans end before their parent.
- **The `invoke_agent` span** is the in-process kind (`gen_ai.invoke_agent.internal`, span kind INTERNAL). It carries `gen_ai.operation.name`, `gen_ai.agent.name`, `gen_ai.conversation.id` and `gen_ai.agent.invocation.root`. It leaves out `gen_ai.provider.name`, which the conventions require only on the remote `gen_ai.client.invoke_agent` span, and there is no model provider in these examples.

## Run it

Requires [uv](https://docs.astral.sh/uv/) and Python 3.12+.

```bash
uv sync
uv run python examples/repeated_vs_separate.py
uv run python examples/repeated_vs_separate.py --no-ids
uv run python examples/no_commitment_id.py
uv run python examples/backed_by_decision.py
uv run python examples/metadata_only.py
OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT=EVENT_ONLY uv run python examples/metadata_only.py
uv run python examples/repeated_vs_separate.py | uv run python -m commitment_examples.summarise
uv run pytest
```

The tests check:

- the expected counts for each scenario;
- that each event is correlated to its `invoke_agent` span;
- the decision join in scenario 3;
- that no message text, description or amount appears in the exported output when capture is off;
- that every emitted event validates against the schema;
- that each exported due time is exactly as stated: a date stays a date, and no due time means no attribute;
- that IDs follow an opaque prototype convention (`C<n>`, `msg-…`, `resp-…`, `cust-<n>`) and share no token with the message or description;
- with capture off, that no distinctive word, number or "order X" reference from the message store or descriptions appears in any exported attribute or span name, and that only allowlisted metadata keys are exported. The check treats `_` as part of a word, so a tool name like `issue_refund` is not counted as leaking "refund";
- a negative control. Both matchers run on the same exported events from one scenario 1 run. Content matching joins each event's `gen_ai.commitment.message.id` to the application's message store and order records, which stay out of telemetry, and keys on the promise wording, amount and `gen_ai.commitment.due_time`. That wrongly merges C2 into C1 and gives 1 commitment. ID matching on `gen_ai.commitment.id` gives 2. A mutation check confirms the ID count drops to 1 if Wednesday reuses C1.

Trace ids, span ids and observed timestamps change on every run. Event timestamps are fixed to the scenario's message times.

## Dependency on #844

`gen_ai.authorization.decision.id` and the `gen_ai.authorization.decision` event come from [PR #844](https://github.com/open-telemetry/semantic-conventions-genai/pull/844), which is still open. Scenario 3 emits only #844's required attributes plus `gen_ai.tool.call.id`. If #844 renames or reshapes them, these examples will follow.

## Credits

- Scenario 1 is based on the synthetic refund case that [@rajeshsoma-git](https://github.com/rajeshsoma-git) proposed in #866 (three message references, two commitments, unknown without IDs). It is self-contained here and will be aligned with his fixture if he publishes one.
- The layout (short scenario scripts, a provisional JSON Schema for the attributes object, pytest checks) follows his [agent-authorization-decision-examples](https://github.com/rajeshsoma-git/agent-authorization-decision-examples) prototype for #766/#844, so #844 reviewers find it familiar. No code was copied from it.

## Licence

Apache License 2.0. See `LICENSE`.
