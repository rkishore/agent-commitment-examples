# Contract

- **Reader:** OpenTelemetry GenAI SIG reviewers of issue #866 (and #844 reviewers who know the decision-event prototype).
- **Must show:** the `gen_ai.commitment` event from provisional SPEC v2.3.3 for #866 ([docs/SPEC.md](docs/SPEC.md); the code implements v2.3.3), emitted through the OpenTelemetry Python SDK and correlated to an `invoke_agent` span, on four scenarios: repeated vs separate (with and without IDs), no commitment ID, metadata only, and an optional decision link (depends on #844; not part of the base event).
- **Out of scope:** how a commitment is detected; whether it was kept, fulfilled or is overdue; the condition of a conditional commitment; production use.
- **Also tested:** SPEC v2.3 §6 variants (a)-(f) with replacement edge cases, rajeshsoma-git's adapted fixture (Apache-2.0, `3dfc7be`), arjun2075's revision cases A-D, and the SPEC v2.3.2 identifier rules (rules 3-4). These are tests, not scenario scripts.
- **Exit checklist:**
  - [ ] Attribute names match SPEC v2.3 verbatim; `gen_ai.commitment.*` is closed to those names; schema validates every emitted event.
  - [ ] Type, strength, ID and due time are read from the application's commitment record (rule 11); a record without type or strength gives an event without them (tested). Scenario 1 gives 3 message references and 2 known commitments; the no-ID variant gives 0 known plus 3 events of unknown relationship.
  - [ ] No ID, no producer or `unknown_service*` is reported as unknown relationship, never merged; identity is per producer (tested with the adapted fixture: all 16 cases match); a non-string, empty or whitespace-only ID, `service.name` or `service.namespace` is refused by the emitter or pipeline and read as absent by the summariser, which counts present-but-malformed commitment IDs separately in `malformed_id_events` and absent ones in `missing_id_events` (missing + malformed == `events_without_id`) without changing any grouping (SPEC v2.3.2 rules 3-4; rajeshsoma-git's nine-event case is tested).
  - [ ] Nothing reads a repeated ID as unchanged terms, or a missing decision ID as unauthorized.
  - [ ] Scenario 3 joins commitment and decision by `gen_ai.authorization.decision.id` in one trace.
  - [ ] With content capture off, exported output holds no message text and no description.
  - [ ] Negative control on the same exported events: content matching gives 1 commitment, ID matching gives 2.
  - [ ] `uv run pytest` passes.
