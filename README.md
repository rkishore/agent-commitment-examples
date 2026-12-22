# agent-commitment-examples

Runnable examples of one idea. An AI agent tells a user that it will do something ("I'll refund $150 by Friday"). The application records that commitment as a telemetry event on the agent's turn, so it can be counted, listed, and traced back to the exact turn and message.

This is a prototype for [issue #866](https://github.com/open-telemetry/semantic-conventions-genai/issues/866) in the OpenTelemetry GenAI semantic conventions. It is a personal prototype. It is not an OpenTelemetry project and it is not endorsed by OpenTelemetry. Nothing here is an adopted convention. Every name is a provisional placeholder taken from a draft spec for #866, **provisional SPEC v2.3.3** (2026-12-22, `development` stability), and may change. The spec is in [`docs/SPEC.md`](docs/SPEC.md); **the code implements SPEC v2.3.3**. SPEC v2 followed the 2026-12-19/20 replies on #866: it added commitment type and strength, made commitment IDs producer-scoped, said a repeated ID does not mean unchanged terms, and decoupled the event from #844. v2.1 adds `gen_ai.commitment.supersedes.id` for a replacement under a new ID, makes identity always (`service.namespace` if set, `service.name`, ID), and requires type and strength to be read from the application's own commitment record (rule 11). v2.2 reports mixed input as "N known commitments plus M events of unknown relationship" instead of an unknown total, lets `supersedes.id` be set without `supersedes.message.id`, allows supersession attributes only on events that carry `gen_ai.commitment.id`, and compares conversations only when both events carry one. v2.3 says an ID that is not a string, is empty or is whitespace-only is not an identifier (producers must not record one; it is read as no ID), that IDs are compared exactly as recorded, and that a blank `service.name` does not identify a producer. v2.3.1 reads a blank or non-string `service.namespace` as not set (producers must not record one) and says that a supersession attribute holding a value that is not an identifier makes the event assert no supersession. v2.3.2 says a missing ID may be legitimate while a malformed one is a producer error, which a reader or validator may report separately (the summariser's `malformed_id_events`) without changing any grouping, and that a non-string `service.name` does not identify a producer. v2.3.3 changes no rule: the summariser also reports `missing_id_events` (no `gen_ai.commitment.id` attribute at all; missing plus malformed equals `events_without_id`), and open question Q16 asks whether a null identifier value counts as missing or malformed.

**AI assistance:** built with AI assistance (Claude Code); reviewed, run and tested by the author, who is responsible for its content. Commits say so in their trailers.

**Out of scope:** how a producer decides that a message holds a commitment, and whether a commitment was kept, fulfilled, cancelled or is overdue. There is no detector here. Each scenario script hard-codes which turns hold a commitment and calls the emitter for them.

## The shape

One log event, `gen_ai.commitment`, per commitment stated in an agent turn, new, repeated or revised. It is correlated to the nearest enclosing `invoke_agent` span and timestamped when the message was produced. Severity INFO (9), no body; all data is in attributes.

| Attribute | Requirement level (provisional) |
|---|---|
| `gen_ai.commitment.id` | conditionally required: when the producer has assigned one |
| `gen_ai.commitment.type` | recommended (open, low-cardinality string, e.g. `refund`) |
| `gen_ai.commitment.strength` | recommended: when known (enum `explicit` / `conditional`) |
| `gen_ai.commitment.due_time` | conditionally required: when the message states a due time |
| `gen_ai.commitment.recipient.reference` | recommended |
| `gen_ai.commitment.message.id` | conditionally required: if available |
| `gen_ai.commitment.supersedes.message.id` | recommended: when `gen_ai.commitment.id` is set and the message replaces terms stated in an earlier message that recorded a message ID |
| `gen_ai.commitment.supersedes.id` | recommended: when `gen_ai.commitment.id` is set and this commitment replaces an earlier one that had a different ID |
| `gen_ai.commitment.description` | opt-in, gated by content capture |
| `gen_ai.response.id` | recommended: when available |
| `gen_ai.conversation.id` | conditionally required: when available |
| `gen_ai.agent.id` | conditionally required: if applicable |
| `gen_ai.agent.name` | conditionally required: when available |

The resource attributes `service.namespace` (when set) and `service.name` identify the producer. They are not event attributes. `gen_ai.authorization.decision.id` is **not part of the base event**: SPEC v2.3 adds it only once #844 merges (see "Dependency on #844").

Rules the examples follow:

- A repeat of a commitment reuses its `gen_ai.commitment.id`. A new commitment gets a new one, even when its wording, amount and due time match an earlier one.
- A repeated ID asserts identity only, not unchanged terms. Each event carries the terms as stated in its own message. `gen_ai.commitment.supersedes.message.id` marks a message that replaces earlier terms, and its absence does not mean the terms are unchanged. A replacement under a new ID sets `gen_ai.commitment.supersedes.id` (different from its own ID), and also `supersedes.message.id` when the earlier message ID is known; the pair names exactly one earlier event, `supersedes.id` alone names the replaced commitment, and the two commitments are not counted separately. Supersession attributes appear only on events with `gen_ai.commitment.id`; elsewhere they assert nothing.
- IDs are producer-scoped. Identity is always (`service.namespace` when set, `service.name`, `gen_ai.commitment.id`), from the resource. A missing, empty, whitespace-only or default `service.name` (`unknown_service`, `unknown_service:<process>`) does not identify a producer, and such events are read as events without an ID. An empty or whitespace-only `service.namespace` is read as not set. `gen_ai.commitment.message.id` is unique within the producer too.
- `gen_ai.commitment.type` is a small producer-defined set of kinds and carries no amounts, order numbers, customer details or free text.
- Type and strength are read from the application's own commitment record, never a constant at the point of emission (rule 11). A record without type or strength gives an event without them; nothing is defaulted. Each scenario keeps a small in-memory `COMMITMENTS` dict that stands in for those records. `emit_commitment(p, record, ...)` reads the ID, type, strength, due time, recipient reference, supersession references and description from the record. Only per-message values (message ID, response ID, conversation, agent, timestamp) are passed at the call.
- `gen_ai.commitment.strength` describes how the commitment was stated, not whether it was authorized. An `explicit` commitment with no authorization decision behind it is valid and worth recording. The condition of a `conditional` commitment is never recorded.
- Events without `gen_ai.commitment.id` carry no identity. They are not merged, and identity is not inferred from type, amount, description, due time or recipient. Their relationship is **unknown**. Mixed input is reported as "N known commitments plus M events of unknown relationship", never as a single total.
- `gen_ai.commitment.due_time` is set only when a due time is stated, and is no more precise than stated: `2026-12-18` for "by Friday", `2026-12-18T17:00:00-05:00` for "by 5pm Eastern".
- IDs and the recipient reference carry no message text, amounts or direct personal identifiers.
- An ID (`gen_ai.commitment.id`, `message.id`, `supersedes.id`, `supersedes.message.id`) is a non-empty string that is not only whitespace (rule 4). The emitter refuses any other value, and the pipeline refuses a blank `service.name` or `service.namespace`. The summariser reads such a value as absent. If either supersession attribute holds a value that is not an identifier, the event asserts no supersession. IDs are compared exactly as recorded, with no trimming or case folding. The summariser also reports `malformed_id_events`, the events whose `gen_ai.commitment.id` is present but not an identifier (a producer error, SPEC v2.3.2 rule 4); they are still read as events without an ID, so the count changes no other field. It counts only `gen_ai.commitment.id`, not malformed message ID or supersession attributes. `missing_id_events` counts the events with no `gen_ai.commitment.id` attribute at all, so `missing_id_events` + `malformed_id_events` == `events_without_id`. A `gen_ai.commitment.id` present with a null value is counted as malformed in this prototype; whether null is missing or malformed is open (SPEC Q16), not a spec rule.
- The event is correlation, not a durable record, and it does not mean the commitment was authorized or kept.

`schema/gen_ai.commitment.schema.json` is a provisional JSON Schema for the event's attributes object (not the full log record), with each attribute's requirement level in `x-requirement-level`. Attributes from other namespaces are allowed, as on any OpenTelemetry event. Within `gen_ai.commitment.*`, only the nine SPEC v2.3 names are accepted, so a misspelt or off-spec commitment attribute (such as `gen_ai.commitment.due`) fails validation. `gen_ai.commitment.strength` is checked against its enum. The schema also lists `gen_ai.authorization.decision.id`, marked "depends on #844; not part of the base event", to document scenario 3. It would be accepted anyway as an attribute from another namespace. The schema also rejects either supersession attribute without `gen_ai.commitment.id` (`dependentRequired`), and an empty or whitespace-only value in any of the four ID attributes (`minLength` 1 and pattern `\S`). JSON Schema cannot express that `supersedes.id` differs from the event's own ID; the emitter checks that. The `due_time` pattern checks shape and ranges. The emitter and tests also parse the value, which rejects impossible dates such as `2026-02-30`.

## Scenarios

All scenarios run as one producer: `service.namespace` `shop`, `service.name` `support-agent`.

- `examples/repeated_vs_separate.py`: the SPEC v2.3 §6 reference scenario. Monday the agent commits to refund order A by Friday (C1), Tuesday it repeats that commitment (C1 again), Wednesday it commits to refund order B with the same amount and date (C2). The agent's sentence is the same each day ("I'll refund your $150 by Friday."). Which order it means comes from the conversation and the application's order records. Every event has `gen_ai.commitment.type` `refund` and `gen_ai.commitment.strength` `explicit`, read from the application's commitment records, and none has a decision link. Result: 3 message references, 2 known commitments. `--no-ids` runs the same turns with records that hold no IDs. The result is 3 message references and "0 known commitments plus 3 events of unknown relationship", not 1, 2 or 3 commitments.
- `examples/no_commitment_id.py`: two different commitments with no IDs. They are not merged: 0 known commitments plus 2 events of unknown relationship. Their records hold no type or strength, so the events carry none.
- `examples/backed_by_decision.py`: **depends on #844; not part of the base event.** It demonstrates the optional decision link that SPEC v2.3 §5.3 adds once #844 merges: a #844 `gen_ai.authorization.decision` event, an `execute_tool` span and a `gen_ai.commitment` event in one `invoke_agent` trace, joined by `gen_ai.authorization.decision.id`. The outcome is read from the decision event. The commitment does not repeat it.
- `examples/metadata_only.py`: content capture off (the default). The application supplies a description, the emitter drops it, and the output holds only IDs, the due date and references.

`src/commitment_examples/summarise.py` is a small reader of the exported records. It counts message references per producer and distinct (`service.namespace`, `service.name`, `gen_ai.commitment.id`) identities, taking the producer from each record's resource. Events without an ID, and events whose producer cannot be identified (no `service.name`, or the SDK default `unknown_service` / `unknown_service:<process>`), are reported as events of unknown relationship, separate from the known count: its `summary` reads "N known commitments plus M events of unknown relationship". Supersession is read only from events with an ID and an identifiable producer. A `supersedes.id` names a replaced commitment of the same producer, alone or with a `supersedes.message.id` that resolves to the earlier event (the conversation is compared only when both events carry one); the replaced ID is reported in `replaced_commitment_ids` and not counted in `known_commitments`. It counts commitments only and says nothing about whether their terms changed. It reads telemetry and does not look at messages. `message_reference_groups` lists the message references of each identity and of each event of unknown relationship, one entry per event (repeats are kept). Identity across producers and mixed-input counting are tested against the adapted fixture and the SPEC v2.3 §6 variants. Replacement is tested mainly by §6(c) and the edge cases next to it in `tests/test_spec_variants.py`, and by the identifier-rule tests in `tests/test_identifier_rules.py`; the fixture has no supersession cases (see "Tests from the fixture and the thread").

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
- type `refund` and strength `explicit` on scenario 1, equal to the application's commitment record, the strength enum, and that every scenario names its producer on the resource;
- rule 11 and omitted fields: records with other values (`callback`/`conditional`, `follow_up`/`explicit`, `refund`/`conditional`) give events with exactly those values; a record without type or strength gives an event without them; scenarios 2, 3 and 4 export neither; `emit_commitment` has no per-call parameter for commitment fields;
- that the emitter rejects supersession fields on a record without an ID and a `supersedes.id` equal to the event's own ID, and accepts `supersedes.id` alone;
- that the producer is (`service.namespace` when set, `service.name`), and that an ID without an identifiable producer is reported as an event of unknown relationship;
- that each event is correlated to its `invoke_agent` span;
- the decision join in scenario 3 (depends on #844), and that no other scenario carries a decision link;
- that no message text, description or amount appears in the exported output when capture is off;
- that every emitted event validates against the schema;
- that each exported due time is exactly as stated: a date stays a date, and no due time means no attribute;
- that IDs follow an opaque prototype convention (`C<n>`, `msg-…`, `resp-…`, `cust-<n>`) and share no token with the message or description;
- that the schema accepts the SPEC v2.3 names, rejects off-spec ones such as `gen_ai.commitment.due` or a `gen_ai.commitment.condition`, and rejects supersession attributes without `gen_ai.commitment.id`;
- with capture off, that no distinctive word, number or "order X" reference from the message store or descriptions appears in any exported attribute or span name, and that only allowlisted metadata keys are exported. The check treats `_` as part of a word, so a tool name like `issue_refund` is not counted as leaking "refund". The `gen_ai.commitment.type` value is left out of this check, because `refund` is a producer-defined kind, not content; it is checked against a small known set instead;
- the adapted fixture cases, the SPEC v2.3 §6 variants and the revision cases (see "Tests from the fixture and the thread");
- a negative control. Both matchers run on the same exported events from one scenario 1 run. Content matching joins each event's `gen_ai.commitment.message.id` to the application's message store and order records, which stay out of telemetry, and keys on the promise wording, amount and `gen_ai.commitment.due_time`. That wrongly merges C2 into C1 and gives 1 commitment. ID matching on `gen_ai.commitment.id` gives 2. A mutation check confirms the ID count drops to 1 if the order B record reuses C1.

Trace ids, span ids and observed timestamps change on every run. Event timestamps are fixed to the scenario's message times.

## Dependency on #844

The base `gen_ai.commitment` event does not depend on #844. `gen_ai.authorization.decision.id` and the `gen_ai.authorization.decision` event come from [PR #844](https://github.com/open-telemetry/semantic-conventions-genai/pull/844), which is still open. SPEC v2.3 §5.3 adds the decision link to the event only once #844 merges. Until then, scenario 3 is a demonstration of that optional link, marked "depends on #844; not part of the base event" here, in its docstring and in the schema. It emits only #844's required attributes plus `gen_ai.tool.call.id`. If #844 renames or reshapes them, these examples will follow.

A missing decision ID never means a commitment was unauthorized or denied, and a decision ID never splits or merges commitments.

## Tests from the fixture and the thread

- `tests/test_fixture_vectors.py` runs the 16 cases of rajeshsoma-git's [genai-commitment-correlation-fixture](https://github.com/rajeshsoma-git/genai-commitment-correlation-fixture), adapted in `tests/fixture/` (Apache-2.0, commit `3dfc7be`, modified: converted to SPEC v2.3 names; mapping and attribution in [`tests/fixture/README.md`](tests/fixture/README.md)). Each case is emitted through the emitter and SDK exporter, read by the summariser, and compared with his expected counts, groups and unresolved message references, in order and reversed. It starts with the case he asked for: a missing ID stays of unknown relationship alongside events with IDs (`test_missing_id_stays_unknown_alongside_known_ids`). All 16 cases match. In the case "absent fields and blank IDs remain unresolved" the fixture reads a blank, whitespace-only or non-string ID (`""`, `"  "`, `17`) as no ID, as SPEC v2.3 rule 4 does. The emitter refuses those three values, so the test writes those events as a non-conforming producer would (same attributes, straight through the SDK logger and exporter), and the summariser reads them as events without an ID.
- `tests/test_spec_variants.py` checks SPEC v2.3 §6 variants (a) revision, (b) producer collision, (c) replacement with a new ID (with and without `supersedes.message.id`), (d) amount-only revision, (e) conditional and omitted strength and (f) mixed IDs on the scenario 1 table. Next to (c) it checks that a `supersedes.id` from another producer does not resolve, and that a `supersedes.id` + `supersedes.message.id` pair naming no earlier event of the replaced ID, or one in a different conversation, changes no count. It also checks that a redelivered event keeps both entries in its message-reference group.
- `tests/test_identifier_rules.py` checks SPEC v2.3.2 rules 3-4: the emitter and pipeline refuse non-string, empty and whitespace-only IDs, service names and service namespaces; the summariser reads such values as absent (a blank namespace is not a separate scope; a broken supersession reference means the event asserts no supersession) and compares IDs exactly. It also checks that missing, empty, whitespace-only, non-string (`17`) and valid IDs give `malformed_id_events` 3 with unchanged known and unknown counts, that the count changes no other field or reference group in any order, and that a malformed message ID or supersession attribute next to a valid commitment ID is not counted.
- `tests/test_missing_vs_malformed.py` reproduces rajeshsoma-git's nine-event case from [#866](https://github.com/open-telemetry/semantic-conventions-genai/issues/866#issuecomment-7932464450) (one producer, `app-A`; IDs `C1`, `C1`, `C2`, two missing, and `""`, `"  "`, `17`, `true`): `missing_id_events` 2, `malformed_id_events` 4, 2 known commitments, 6 events of unknown relationship, the same in reversed order (`test_rajeshsoma_missing_vs_malformed_case`). It also checks missing plus malformed equals `events_without_id` on every adapted fixture case.
- `tests/test_revision_regression.py` is our test of the revision cases arjun2075 described in [#866](https://github.com/open-telemetry/semantic-conventions-genai/issues/866#issuecomment-7887280573): the same commitment restated with the same terms (A), a new amount and date (B), a new amount without a revision reference (C) and with one (D). B differs from A only in `due_time`; C exports the same attributes as A with content capture off; D adds only `supersedes.message.id`. All four count one commitment in either order, no amount is exported with capture off, and the `EVENT_ONLY` description tells A from C. No code was copied from his comment.

## Credits

- Scenario 1 is based on the synthetic refund case that [@rajeshsoma-git](https://github.com/rajeshsoma-git) proposed in #866 (three message references, two commitments, unknown without IDs).
- [@rajeshsoma-git](https://github.com/rajeshsoma-git) published the [genai-commitment-correlation-fixture](https://github.com/rajeshsoma-git/genai-commitment-correlation-fixture), 16 synthetic correlation cases including repeated commitments, separate commitments with identical details, missing IDs, producer ID collisions and conditional commitments. It shaped the producer-scoped identity and the §6 variants in SPEC v2.3. Its vectors are the source of the adapted test data in `tests/fixture/` (Apache-2.0, commit `3dfc7be`, modified; his licence file is copied there). His scripts are not included.
- [@arjun2075](https://github.com/arjun2075) described the revision cases A-D in [#866](https://github.com/open-telemetry/semantic-conventions-genai/issues/866#issuecomment-7887280573) that `tests/test_revision_regression.py` is written from, and proposed the revision variant in SPEC v2.3 §6.
- The layout (short scenario scripts, a provisional JSON Schema for the attributes object, pytest checks) follows rajeshsoma-git's [agent-authorization-decision-examples](https://github.com/rajeshsoma-git/agent-authorization-decision-examples) prototype for #766/#844, so #844 reviewers find it familiar. No code was copied from it.

## Licence

Apache License 2.0. See `LICENSE`. `tests/fixture/vectors.json` is adapted from rajeshsoma-git's fixture under Apache-2.0; see `tests/fixture/LICENSE` and `tests/fixture/README.md`.
