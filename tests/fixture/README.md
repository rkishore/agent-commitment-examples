# Adapted correlation fixture

`vectors.json` here is adapted from rajeshsoma-git's
[genai-commitment-correlation-fixture](https://github.com/rajeshsoma-git/genai-commitment-correlation-fixture),
file `vectors.json` at commit
[`3dfc7be`](https://github.com/rajeshsoma-git/genai-commitment-correlation-fixture/tree/3dfc7beab7d72dbd883d534b03667408284c4ba6),
licensed under the Apache License 2.0. `LICENSE` in this folder is his licence
file, copied unchanged. His repository has no NOTICE file, and its licence text
carries no filled-in copyright line, so there was none to retain.

**Modified.** `convert_vectors.py` (ours) converted the file: fixture field names
became provisional SPEC v2.2 names (unchanged in v2.3) and resource attributes, each event was split
into the application's commitment record and per-message values, and the
expected-result keys were renamed. All 16 case names, every commitment ID,
message ID and other event value (including invalid ones) and every expected
result are unchanged; a null or blank `producer_scope` becomes no `service.name`
(see Mapping). The same
provenance is recorded in the file's `_source` key. His scripts were read, not
run.

`tests/test_fixture_vectors.py` emits each case through `emit_commitment` (except
the three invalid IDs, see Result) and the SDK console exporter, reads the exported records with the summariser, and
compares the result with his expected result, in order and reversed.

## Mapping

| Fixture field | SPEC v2.3 / this prototype |
|---|---|
| `producer_scope` | resource `service.name` (no `service.namespace`). One pipeline per scope. A null or blank scope sets no `service.name`, so the SDK default `unknown_service` applies (unidentifiable producer, rule 3) |
| `commitment_id` | `gen_ai.commitment.id` (record `id`). Absent stays absent, null is omitted, other values are passed as given (the three values rule 4 rejects are written without the emitter, see Result) |
| `message_id` | `gen_ai.commitment.message.id` |
| `type` | `gen_ai.commitment.type` |
| `strength` | `gen_ai.commitment.strength` |
| `due` | `gen_ai.commitment.due_time` |
| `recipient_ref` | `gen_ai.commitment.recipient.reference` |
| `agent` | `gen_ai.agent.id` (and the `invoke_agent` span's agent name) |
| `decision_id` | `gen_ai.authorization.decision.id` (depends on #844; not part of the base event) |
| expected `event_count` / `known_distinct_commitments` / `unknown_relationship_events` | summariser `events` / `known_commitments` / `events_of_unknown_relationship` |
| expected `groups` (`producer_scope`, `commitment_id`, `message_refs`) | `message_reference_groups` grouped by (`service.namespace`, `service.name`, `gen_ai.commitment.id`) |
| message reference `[scope, message_id]` | `[service.name or null, gen_ai.commitment.message.id]` |

## Result

All 16 cases match, in both orders. The case "absent fields and blank IDs
remain unresolved" holds commitment IDs `""`, `"  "` and `17`, which the
fixture reads as no ID. SPEC v2.3 rule 4 says the same: such a value is not an
identifier, producers must not record it, and an event that carries one is
read as an event without an ID. The emitter refuses these three values, so the
test writes those three events as a non-conforming producer would (the same
attributes, logged straight through the SDK logger and exported by the same
console exporter). The schema rejects all three (`minLength` 1 and pattern
`\S`). The data was not changed.
