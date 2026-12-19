# Contract

- **Reader:** OpenTelemetry GenAI SIG reviewers of issue #866 (and #844 reviewers who know the decision-event prototype).
- **Must show:** the provisional `gen_ai.commitment` event from the issue #866 draft spec, emitted through the OpenTelemetry Python SDK and correlated to an `invoke_agent` span, working on four scenarios: repeated vs separate (with and without IDs), no commitment ID, backed by a #844 decision, metadata only.
- **Out of scope:** how a commitment is detected; whether it was kept, fulfilled or is overdue; commitment type and strength; production use.
- **Exit checklist:**
  - [ ] Attribute names match the draft spec verbatim; schema validates every emitted event.
  - [ ] Scenario 1 gives 3 message references and 2 commitment IDs; the no-ID variant gives "unknown".
  - [ ] Events without an ID are never merged (scenario 2).
  - [ ] Scenario 3 joins commitment and decision by `gen_ai.authorization.decision.id` in one trace.
  - [ ] With content capture off, exported output holds no message text and no description.
  - [ ] Negative control on the same exported events: content matching gives 1 commitment, ID matching gives 2.
  - [ ] `uv run pytest` passes.
