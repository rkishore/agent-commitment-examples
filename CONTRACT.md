# Contract

- **Reader:** OpenTelemetry GenAI SIG reviewers of issue #866 (and #844 reviewers who know the decision-event prototype).
- **Must show:** the `gen_ai.commitment` event from provisional SPEC v2.1 for #866 ([docs/SPEC.md](docs/SPEC.md); the code implements v2.1), emitted through the OpenTelemetry Python SDK and correlated to an `invoke_agent` span, on four scenarios: repeated vs separate (with and without IDs), no commitment ID, metadata only, and an optional decision link (depends on #844; not part of the base event).
- **Out of scope:** how a commitment is detected; whether it was kept, fulfilled or is overdue; the condition of a conditional commitment; production use. Pending: SPEC v2.1 §6 variants (a)-(e) (await the licensed fixture).
- **Exit checklist:**
  - [ ] Attribute names match SPEC v2.1 verbatim; `gen_ai.commitment.*` is closed to those names; schema validates every emitted event.
  - [ ] Type, strength, ID and due time are read from the application's commitment record (rule 11). Scenario 1 carries type `refund`, strength `explicit`, no decision link; gives 3 message references and 2 commitments; the no-ID variant gives "unknown".
  - [ ] Identity is (`service.namespace`, `service.name`, ID); no producer, `unknown_service*`, or no ID gives "unknown", never merged.
  - [ ] Nothing reads a repeated ID as unchanged terms, or a missing decision ID as unauthorized.
  - [ ] Scenario 3 joins commitment and decision by `gen_ai.authorization.decision.id` in one trace.
  - [ ] With content capture off, exported output holds no message text and no description.
  - [ ] Negative control on the same exported events: content matching gives 1 commitment, ID matching gives 2.
  - [ ] `uv run pytest` passes.
