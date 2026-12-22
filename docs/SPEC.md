# Provisional spec: `gen_ai.commitment` event (issue #866)

Status: v2.3.3 (2026-12-22). Provisional draft for implementation in examples;
not an OpenTelemetry document; names are placeholders for discussion
in [#866](https://github.com/open-telemetry/semantic-conventions-genai/issues/866). Everything here is `development` stability. Names below are the
single source of truth for the examples in this repository; implement them
verbatim.

References: #866 is [issue #866](https://github.com/open-telemetry/semantic-conventions-genai/issues/866) and #844 is
[PR #844](https://github.com/open-telemetry/semantic-conventions-genai/pull/844) (open, unmerged), both in
[open-telemetry/semantic-conventions-genai](https://github.com/open-telemetry/semantic-conventions-genai). File paths such as
`model/gen-ai/events.yaml`, `docs/README.md` and `AGENTS.md` refer to that
repository, not to this one.

Changes since v2.3.2 (from rajeshsoma-git's nine-event missing-versus-malformed
case on issue #866). No rule changed; no YAML, attribute, enum member,
requirement level or name changed:
- The prototype's summary also reports `missing_id_events`, the events with no
  `gen_ai.commitment.id` attribute at all, so missing plus malformed equals the
  events without an ID. A test reproduces his case (2 missing, 4 malformed, 2
  known commitments, 6 events of unknown relationship, the same in reversed
  order).
- New open question Q16: whether an identifier attribute whose value is null
  counts as missing or malformed.

Changes since v2.3.1 (from rajeshsoma-git's comment on issue #866: an absent
ID can be legitimate, while a malformed one is a producer bug that a reader or
validator may want to surface). §4 prose only; no YAML, attribute, enum member,
requirement level or name changed:
- Rule 4: a missing ID may be legitimate, a malformed one is a producer error. A
  reader or validator can report events carrying a malformed identifier
  attribute separately, for example as a count, but still reads them as rule 4
  says; reporting changes no grouping result. The prototype reports only
  malformed `gen_ai.commitment.id` values (`malformed_id_events`).
- Rule 3: a non-string `service.name` does not identify a producer (the
  prototype already read it so).

Changes since v2.3 (from an independent verification of prototype commit
`edf6d7b`; two findings fixed; a third, adding the empty/whitespace-only
restriction to the §5.2 `supersedes.*` notes, not applied because rule 4
covers it). §4 prose only; no YAML, attribute, enum member, requirement level or
name changed. An editorial correction the same day (still v2.3.1) extended the
not-set reading and the producer MUST NOT to a non-string `service.namespace`,
and corrected this list:
- Rule 4: if either supersession attribute holds a value that is not an
  identifier, the event asserts no supersession (replaces an ambiguous
  parenthetical).
- Rule 3: a `service.namespace` that is not a string, is empty, or contains
  only whitespace is treated as not set; producers MUST NOT record one.

Changes since v2.2 (from an independent review of prototype commit `5f02f00`). No attribute, enum member, requirement
level or name changed:
- Rule 4: a `gen_ai.commitment.id` that is not a string, is empty or is
  whitespace-only is not an identifier; producers MUST NOT record one, and such
  an event is read as an event without an ID. Identifiers are compared exactly as
  recorded. The same applies to `message.id`, `supersedes.id` and
  `supersedes.message.id`.
- Rule 3: an empty or whitespace-only `service.name` does not identify a producer.
- §5.2 YAML: the `gen_ai.commitment.id` and `gen_ai.commitment.message.id` notes
  gain "MUST NOT be empty or contain only whitespace".
- §6 and §8: stale "pending until the fixture has a licence" text replaced.
  rajeshsoma-git's fixture is Apache-2.0 since `3dfc7be`; the prototype adapts
  its 16 vectors with attribution and exercises variants (a)-(f) and arjun2075's
  revision cases A-D. §6 notes that the fixture's blank-ID case is covered by
  rule 4.

Changes since v2.1 (from an independent review of v2.1). No
attribute, enum member or requirement level was added, removed or renamed; two
level conditions were narrowed:
- Supersession attributes may be set only on events that carry
  `gen_ai.commitment.id`, and refer only to an earlier event or commitment that
  carried one; elsewhere they assert nothing (rule 4). `supersedes.id` MUST differ
  from the event's own ID. Both `supersedes.*` conditions (table, §5.1) now start
  "When `gen_ai.commitment.id` is set"; `supersedes.message.id` also needs an
  earlier message ID.
- `supersedes.id` MAY be set without `supersedes.message.id` (it then names the
  replaced commitment, not one event); `supersedes.message.id` for a new-ID
  replacement still requires `supersedes.id`. Rule 2, registry notes, §6(c) agree.
- Rule 4: mixed input is reported as "N known commitments plus M events of
  unknown relationship" (author's decision). New §6 variant (f), pending in
  prototypes.
- Rule 3: `gen_ai.commitment.message.id` MUST be unique within the producer;
  events from an unidentified producer are read as events without an ID (rule 4).
- Rule 2: conversation constrains resolution only when both events carry
  `gen_ai.conversation.id`; resolution does not depend on arrival order; the
  producer's record decides revision vs replacement; "current" status wording
  removed; a replaced ID that reappears is left to Q15.
- Rule 11: "hard-coded" → "a constant at the point of emission"; the event carries
  the record's values when the message was produced. "Producer's record" removed
  from the type and strength registry notes.
- §5.1 note: "correlation, not a durable record" restored; identity triple says
  namespace "when set"; unidentified producers and summaries covered.
- Strength registry note gains an omission note. Registry notes for
  `message.id`, `supersedes.message.id` and `supersedes.id` rewritten to match
  rules 2-3.
- §6: (d) relabelled as derived from arjun2075's stream B (amount only); (e) uses
  `reshipment` and states C2 is not superseded; (c) adds the `supersedes.id`-only
  case; no-ID variant states 0 known + 3 unknown.
- Q7 states that `gen_ai.evaluation.result` values come from evaluator libraries
  (not a precedent for application-supplied values). Q15 extended. Credits
  reworded for the ID-scope question. Internal references removed from normative
  text.

Changes since v2 (from an independent review of v2):
- New `gen_ai.commitment.supersedes.id` (`recommended`) for a replacement under a
  new ID; rule 2 says how the supersession pair is set and resolved. §6 variant (c).
- Rule 3: identity is always (`service.namespace` if set, `service.name`, ID); the
  "globally unique" escape is removed; a default `unknown_service*` name does not
  identify a producer. Q13 updated.
- New rule 11: type and strength are read from the producer's commitment record.
  Q7 names type and strength. Strength stays `recommended` (author's decision).
- Rule 5 tightened (fixed set defined in advance; document the values). Rule 6 now
  also covers type. Rule 7 says the producer applies the content gate.
- Rule 2 notes that amount is visible only in the opt-in description.
- §5.1 note trimmed to reading rules; decision-ID splitting rule moved into the
  §5.3 YAML note. §6 adds variants (c)-(e), all pending in prototypes.
- Rationale for open `type` rewritten; precedents that rest on unmerged #844 are
  marked. Q3, Q4, Q6 (supersession levels), Q8 (wording), Q14, Q15 updated.
- §3: resource-attribute paragraph added (grouping on `main`, identity here).
  Registry example `msg-41` → `msg-mon`.

Changes from v1 to v2 (corrected):
- Added `gen_ai.commitment.type` (open, low-cardinality string) and
  `gen_ai.commitment.strength` (enum `explicit` / `conditional`), both independent
  of authorization (v2: strength in rule 6, type in the §5.1 note; v2.1: rule 6).
- A repeated ID asserts identity only; added
  `gen_ai.commitment.supersedes.message.id` (rule 2). Resolved Q8.
- IDs are producer-scoped (rule 3).
- Decoupled from #844: the base event targets `main`; the decision link moved to
  §5.3. Q10 changed.
- Open questions: Q13, Q14, Q15 new; Q4 (commitment has support), Q6 (type level),
  Q8, Q10 and Q12 (applies once §5.3 is added) changed.
- §6: type and strength added, plus revision and producer-collision variants.
- Rules renumbered. v1 → v2/v2.1: 1→1, 2→4, 3→7, 4→8, 5→9, 6→10. Rules 2, 3, 5, 6
  are new in v2; rule 11 is new in v2.1. "AGENTS.md rule 6" (Q7) is a repo rule,
  not spec rule 6.

## 1. Summary and scope

An agent can tell a user that it will do something ("I'll refund $150 by Friday").
This spec defines **one log event**, `gen_ai.commitment`, recorded on each agent
turn that makes or repeats a commitment, so the commitment can be counted (also
by kind), listed, and traced back to the exact turn and message.

In scope: the event, its attributes, how it is correlated to the agent trace, how
repeated, revised and replaced commitments are identified, and the scope of
commitment IDs. The event stands on its own on `main`; an optional link to an
authorization decision is added once #844 merges (§5.3).

Out of scope (non-goals):
- How a producer determines that a message contains a commitment.
- Whether a commitment was kept, fulfilled, cancelled, or is overdue.
- The condition of a conditional commitment (not recorded, not even opt-in).

## 2. The event

- **Name:** `gen_ai.commitment`
- **Stability:** `development`
- **Severity:** INFO (severity number 9), as for `gen_ai.client.realtime_session.started` on `main`.
- **Body:** none. All data is in attributes (as in `gen_ai.evaluation.result`).

Why this name: the thing recorded is the commitment itself, so the event is
`gen_ai.commitment` and its attributes live under `gen_ai.commitment.*`, as
`gen_ai.evaluation.result` uses `gen_ai.evaluation.*` on `main` (#844, unmerged,
does the same with `gen_ai.authorization.decision`). A verb suffix such as
`.made` was rejected because the event is also recorded for repeats.
"Commitment" (not "promise") avoids confusion with language-level promises;
rajeshsoma-git and arjun2075 agreed in #866.

**Emission and correlation** (follows #844's pattern, without depending on it):

- One log event SHOULD be recorded per commitment stated in an agent turn,
  whether the commitment is new, repeated, or revised. A turn that states two
  commitments records two events.
- The event SHOULD be correlated to the nearest enclosing invoke agent span and
  timestamped when the message holding the commitment was produced.
- If the event is recorded after that span has ended or in another process, it
  SHOULD be emitted with the original trace context or a span link.
- The event is correlation, not a durable record: sampled telemetry can drop
  events. The commitment ID joins the event to any producer-owned record.
- The event does not mean the commitment was authorized, is valid, or was kept.
- Who records it: the application or an agent framework hook, through the
  Logs/Events API, at the point where the producer already knows the message
  holds a commitment. Every new attribute is producer-supplied (see Q7, rule 11).

## 3. Attributes

New registry attributes are marked **new**. All are `development`. The
authorization decision link is not part of the base event; see §5.3.

| Attribute | Type | Requirement level | Example | Description | Rationale |
|---|---|---|---|---|---|
| `gen_ai.commitment.id` (new) | string | `conditionally_required`: When the producer has assigned an identifier to the commitment. | `c-123` | Opaque identifier of the commitment, unique within the producer that assigned it. A repeat or revision of the same commitment records the same value. | Separates a repeat of one commitment from a new one without matching on wording, amount, or date. |
| `gen_ai.commitment.type` (new) | string | `recommended` | `refund`, `callback`, `follow_up` | Producer-defined, low-cardinality kind of commitment from a fixed set defined in advance. No customer details, amounts, order numbers, or free text. | Lets teams count commitments by kind by default (e.g. a jump in `refund` after a prompt or model change). |
| `gen_ai.commitment.strength` (new) | enum | `recommended`: When the producer knows whether the commitment is explicit or conditional. | `explicit` | Whether the commitment was stated without conditions (`explicit`) or as depending on a condition (`conditional`). Independent of authorization. | Separates firm commitments from conditional ones with a minimal value set; the condition itself stays out of telemetry. |
| `gen_ai.commitment.due_time` (new) | string | `conditionally_required`: When the message states a due time. | `2026-12-18`, `2026-12-18T17:00:00-05:00` | The date or time by which the agent said the commitment would be done: an ISO 8601 calendar date when only a date is stated, or an ISO 8601 date-time with a UTC offset when a time is stated. | Lets consumers list commitments by stated deadline; omitted when none was stated, and no more precise than stated, so nothing is invented. |
| `gen_ai.commitment.recipient.reference` (new) | string | `recommended` | `cust-123` | Opaque, producer-owned pseudonymous reference to the user the commitment was made to. | Lets consumers group commitments per user without putting PII in telemetry. `recommended` (unlike #844's `opt_in` `decider.reference`) because #866 asks for it on the default metadata-only path; it is pseudonymous, not anonymous, so producers may omit it. |
| `gen_ai.commitment.message.id` (new) | string | `conditionally_required`: If available. | `msg-42` | Identifier of the message that holds the commitment, unique within the producer (rule 3). | Points an audit or complaint at the exact message; distinct per repeat. Also the target of `supersedes.message.id`. |
| `gen_ai.commitment.supersedes.message.id` (new) | string | `recommended`: When `gen_ai.commitment.id` is set and the producer knows this message replaces the terms stated in an earlier message that recorded a `gen_ai.commitment.message.id`. | `msg-mon` | The `gen_ai.commitment.message.id` of the earlier statement whose terms this message replaces. | A repeated ID does not mean unchanged terms; this marks a revision or replacement explicitly. |
| `gen_ai.commitment.supersedes.id` (new) | string | `recommended`: When `gen_ai.commitment.id` is set and this commitment replaces an earlier commitment that had a different `gen_ai.commitment.id`. | `c-122` | The `gen_ai.commitment.id` of the commitment this one replaces. MAY be set without `supersedes.message.id`. | One message can hold several commitments, so the message reference alone does not name the replaced commitment when the ID changes. |
| `gen_ai.commitment.description` (new) | string | `opt_in` | `refund $150 for order A` | Free-text description of what was committed to. Governed by content capture configuration. | Human-readable context for teams that may store content; off by default because it can hold PII and amounts. |
| `gen_ai.response.id` (reuse) | string | `recommended`: When available. | `chatcmpl-123` | The completion that produced the message holding the commitment. | Same fallback join `gen_ai.evaluation.result` uses when span id is not available. |
| `gen_ai.conversation.id` (reuse) | string | `conditionally_required`: When available. | `conv_5j66UpCpwteGg4YSxUnt7lPY` | As defined in the registry. | Groups commitments by conversation; needed to read the reference scenario across days. |
| `gen_ai.agent.id` (reuse) | string | `conditionally_required`: If applicable. | `asst_5j66UpCpwteGg4YSxUnt7lPY` | As defined in the registry. | Lists what each agent has committed to. |
| `gen_ai.agent.name` (reuse) | string | `conditionally_required`: When available. | `support-agent` | As defined in the registry. | Same as above, for agents without a stable id. |

Resource attributes `service.namespace` and `service.name` are not event
attributes. `main` already tells consumers to group by them
(`model/gen-ai/spans.yaml`, `docs/README.md`); this spec also uses them as the
producer part of commitment identity (rule 3).

Choices:
- **Type is an open string, not an enum.** Kinds of commitment are
  domain-specific and no well-known set is agreed yet; `gen_ai.tool.type` is the
  precedent (open string with examples). Enums in this repo are open too (a custom
  value MAY be used when no member applies), so an enum of well-known values stays
  possible later (Q6).
- **Strength is an enum with two members.** The thread asked for a minimal set
  (arjun2075). By repo convention the enum is open: producers may emit custom
  values. Producers that cannot tell omit it rather than guess.
- **Supersession by message, plus ID when the ID changes.** The message ID already
  exists on every event and needs no producer-side counter; `supersedes.id` is
  added only for a new-ID replacement, where the message alone is ambiguous. The
  name is provisional (Q15); the nearest repo precedent is
  `gen_ai.request.previous_response.id`.
- **Due time as an ISO 8601 string (date or date-time), not an epoch int.** This
  repo has no timestamp-valued attributes; core conventions record points in time
  as ISO 8601 strings (`file.created`, `process.creation.time`). A date-only value
  ("by Friday" → `2026-12-18`) avoids inventing a time or zone.
- **Message reference.** The gen_ai registry has no message-id attribute; the only
  one in the repo is `a2a.message.id` (A2A only). `gen_ai.response.id` identifies a
  completion, not an application message. So `gen_ai.commitment.message.id` is
  new, and `gen_ai.response.id` is an extra join.
- **`.reference`, not `.ref` or `_ref`.** `_ref` in this repo means a URI to
  uploaded content (`gen_ai.input.messages_ref`). The only `.reference` precedent
  is #844's `gen_ai.authorization.decider.reference` (unmerged; see Q4).
- **No attribute is `required`.** The event itself is the signal; each field may
  be unavailable to a given producer.

## 4. Rules

1. **Repeats reuse the ID.** When an agent repeats or revises a commitment it
   already made, the producer SHOULD record the same `gen_ai.commitment.id` as the
   earlier event. When the producer assigns identifiers, a new commitment MUST get
   a new one, even when its wording, amount, and due time match an earlier one.
2. **A repeated ID does not mean unchanged terms; supersession is explicit.** A
   repeated `gen_ai.commitment.id` asserts producer identity only. It does not
   imply that the terms (due time, amount, description) are the same as in earlier
   events; each event carries the terms as stated in its own message. Amount has
   no attribute and is visible only in the opt-in description, so on the default
   path an amount-only revision shows only through the supersession reference.
   Whether a change keeps the identifier (revision) or records a new commitment
   that replaces the old one (replacement) is decided by the producer's own record.
   The supersession attributes MAY be set only on an event that carries
   `gen_ai.commitment.id`, and refer only to an earlier event or commitment that
   carried one. When the producer knows a message replaces earlier terms:
   - **Revision (ID kept):** it SHOULD set `gen_ai.commitment.supersedes.message.id`
     to the earlier event's `gen_ai.commitment.message.id`, and does not set
     `gen_ai.commitment.supersedes.id`.
   - **Replacement (new ID):** it SHOULD set `gen_ai.commitment.supersedes.id` to
     the replaced `gen_ai.commitment.id`, which MUST differ from the event's own
     `gen_ai.commitment.id`. It SHOULD also set
     `gen_ai.commitment.supersedes.message.id`. `supersedes.id` MAY be set without
     the message reference (for example, when the earlier event recorded no
     `gen_ai.commitment.message.id`); it then names the replaced commitment but no
     single earlier event. If the producer sets the message reference for a new-ID
     replacement, it MUST also set `gen_ai.commitment.supersedes.id`.

   The message reference can be set only when the earlier event recorded a
   `gen_ai.commitment.message.id`. It names the earlier event with that
   `gen_ai.commitment.message.id` and a `gen_ai.commitment.id` equal to
   `supersedes.id` (replacement) or to the event's own ID (revision), so exactly
   one earlier event is named. Consumers resolve references within the same
   producer (rule 3). When both events carry `gen_ai.conversation.id`, the values
   must be equal for the message reference to resolve; when only one of them
   carries it, the conversation does not affect resolution. A revision recorded in
   a different conversation therefore cannot be referenced by message (Q15).
   Resolution does not depend on the order in which events arrive. After a
   replacement, the replaced commitment is superseded by the replacing one:
   consumers do not count the two as separate commitments. A later event that
   carries an already-replaced ID is recorded as stated; how to read it is open
   (Q15). A supersession attribute on an event without `gen_ai.commitment.id`, or
   from a producer that cannot be identified (rule 3), asserts no relationship; the
   event is read as rule 4 says. The absence of a supersession reference does not
   mean the terms are unchanged.
3. **IDs are producer-scoped.** Commitment identity is always the triple
   (`service.namespace` when set, `service.name`, `gen_ai.commitment.id`), taken
   from the emitting service's resource attributes. Producers MUST keep IDs unique
   across all instances of the service (`service.instance.id` is not part of the
   scope), and MUST keep `gen_ai.commitment.message.id` values unique within the
   same scope. Several agents within one service share its scope. Events from
   different producers that share an ID value are different commitments. A default
   `service.name` (`unknown_service` or `unknown_service:<process>`) does not
   identify a producer, and neither do lost resource attributes. A `service.name`
   that is not a string, is empty, or contains only whitespace does not identify
   a producer either. A `service.namespace` that is not a string, is empty, or
   contains only whitespace is treated as not set; producers MUST NOT record one.
   Events whose producer cannot be identified are read as events without an ID
   (rule 4). One producer spanning several services is Q13.
4. **No merging without an ID.** Events without `gen_ai.commitment.id` carry no
   commitment identity. They must not be merged or deduplicated, and identity
   cannot be inferred from description, due time, amount, type, or recipient. The
   relationship between such events is **unknown**: they are neither the same
   commitment nor known to be different. When events with and without an ID are
   mixed, events with an ID are counted as known distinct commitments by
   producer-scoped identity (rules 2-3), and each event without one is reported
   as an event of unknown relationship, not added to the known count and not
   merged; summaries report "N known commitments plus M events of unknown
   relationship". (Phrased as how to read the data, not as a consumer MUST, which
   the repo does not use.) A `gen_ai.commitment.id` value that is not a string, is
   empty, or contains only whitespace is not an identifier. Producers MUST NOT
   record such a value; an event that carries one is read as an event without an
   ID. Identifier values are compared exactly as recorded, without trimming, case
   folding or other normalization. The same applies to
   `gen_ai.commitment.supersedes.id`, `gen_ai.commitment.message.id` and
   `gen_ai.commitment.supersedes.message.id`. If either supersession attribute
   holds a value that is not an identifier, the event asserts no supersession.
   A missing ID may be legitimate (the producer assigned none), whereas a
   malformed one is a producer error. A reader or validator can report events
   that carry a malformed identifier attribute separately, for example as a
   count; such an event is still read as this rule says, so reporting changes no
   grouping result.
5. **Type is low-cardinality and carries no content.** `gen_ai.commitment.type`
   SHOULD come from a small, fixed set of values the producer defines in advance,
   not a value composed per message. Implementations SHOULD document the possible
   values. It MUST NOT contain amounts, order numbers, customer details, or free
   text.
6. **Type and strength are independent of authorization; the condition is not
   recorded.** `gen_ai.commitment.type` and `gen_ai.commitment.strength` describe
   the commitment, not whether it was authorized. An `explicit` commitment with no
   authorization behind it is valid and is an important case to record. The
   condition of a `conditional` commitment MUST NOT be recorded on this event in
   any attribute, including the description. When the producer does not know the
   strength, it omits the attribute.
7. **Description is content.** `gen_ai.commitment.description` MUST NOT be
   recorded unless content capture configuration enables content on events
   (`EVENT_ONLY` or `SPAN_AND_EVENT`). The producer that records the event (also
   when it is application code) MUST apply that configuration. It is added to the
   list of attributes governed by that configuration (docs/README.md, "Content
   capture configuration"). It is a short summary, so it is treated as bounded and
   has no `_ref` variant (see Q9).
8. **Recipient reference is opaque and pseudonymous.**
   `gen_ai.commitment.recipient.reference` MUST NOT be a direct personal identifier
   such as a name, email address, or phone number. It SHOULD be a pseudonymous key
   that is meaningless outside the producer, and SHOULD NOT be a raw account, CRM,
   or customer number. It is opaque to consumers.
9. **IDs carry no content.** `gen_ai.commitment.id`,
   `gen_ai.commitment.message.id`, `gen_ai.commitment.supersedes.message.id`, and
   `gen_ai.commitment.supersedes.id` MUST NOT embed message text, amounts, or user
   data.
10. **Due time only when stated, no more precise than stated.**
    `gen_ai.commitment.due_time` MUST NOT be set when the message states no due
    time. It MUST be either an ISO 8601 calendar date (`YYYY-MM-DD`) when only a
    date is stated, or an ISO 8601 date-time with an explicit UTC offset (or `Z`)
    when a time is stated.
11. **Type and strength come from the producer's commitment record.**
    `gen_ai.commitment.type` and `gen_ai.commitment.strength` SHOULD be read from
    the producer's own record of the commitment (the state that owns
    `gen_ai.commitment.id`), not composed for each message and not a constant at
    the point of emission. The event carries the record's values at the time the
    message was produced; a revision updates the record, so a later event carries
    the revised values. Prototypes MUST read them from such state.

## 5. YAML sketch (repo `definition/2` model format)

Targets `main` (bd856c8). Does not need #844.

### 5.1 `model/gen-ai/events.yaml`, add after `gen_ai.evaluation.result`

```yaml
  - name: gen_ai.commitment
    brief: >
      This log event records a commitment an agent made to a user in a message:
      a statement that the agent or its operator will do something.
      One log event SHOULD be recorded per commitment stated in an agent turn,
      new, repeated, or revised, correlated to the nearest enclosing invoke agent
      span and timestamped when the message holding the commitment was produced.
    note: >
      If the event is recorded after that span has ended or in another process,
      it SHOULD be emitted with the original trace context or a link. This event
      is correlation, not a durable record: sampled telemetry can drop events,
      and `gen_ai.commitment.id` joins it to any record the producer keeps. It
      does not mean the commitment was authorized or kept.

      A repeated commitment SHOULD record the same `gen_ai.commitment.id`; a new
      commitment MUST get a new one even when its wording, amount, and due time
      match. A repeated identifier does not imply unchanged terms: each event
      carries the terms of its own message, and the `gen_ai.commitment.supersedes.*`
      attributes mark replaced terms.

      Telemetry consumers should group commitments by
      [`service.namespace` and `service.name`](https://opentelemetry.io/docs/specs/semconv/registry/entities/service/):
      commitment identity is (`service.namespace` when set, `service.name`,
      `gen_ai.commitment.id`). Events without `gen_ai.commitment.id`, and events
      whose producer cannot be identified (a default `unknown_service` name or
      lost resource attributes), carry no commitment identity: their relationship
      is unknown, they are not merged, identity cannot be inferred from
      description, due time, amount, type, or recipient, and they are reported
      separately from the count of known commitments.

      The producer that records this event MUST apply
      [content capture configuration](/docs/README.md#content-capture-configuration)
      and records the description only when it includes events (`EVENT_ONLY` or
      `SPAN_AND_EVENT`).

      Instrumentations SHOULD set the severity to INFO (severity number 9) when
      recording this event.
    stability: development
    attributes:
      - ref: gen_ai.commitment.id
        requirement_level:
          conditionally_required: When the producer has assigned an identifier to the commitment.
      - ref: gen_ai.commitment.type
        requirement_level: recommended
      - ref: gen_ai.commitment.strength
        requirement_level:
          recommended: When the producer knows whether the commitment is explicit or conditional.
      - ref: gen_ai.commitment.due_time
        requirement_level:
          conditionally_required: When the message states a due time.
      - ref: gen_ai.commitment.recipient.reference
        requirement_level: recommended
      - ref: gen_ai.commitment.message.id
        requirement_level:
          conditionally_required: If available.
      - ref: gen_ai.commitment.supersedes.message.id
        requirement_level:
          recommended: When `gen_ai.commitment.id` is set and the producer knows this message replaces the terms stated in an earlier message that recorded a `gen_ai.commitment.message.id`.
      - ref: gen_ai.commitment.supersedes.id
        requirement_level:
          recommended: When `gen_ai.commitment.id` is set and this commitment replaces an earlier commitment that had a different `gen_ai.commitment.id`.
      - ref: gen_ai.response.id
        requirement_level:
          recommended: When available.
        note: >
          The completion that produced the message holding the commitment. Helps
          correlate the event when the span id is not available.
      - ref: gen_ai.conversation.id
        requirement_level:
          conditionally_required: When available.
      - ref: gen_ai.agent.id
        requirement_level:
          conditionally_required: If applicable.
      - ref: gen_ai.agent.name
        requirement_level:
          conditionally_required: When available.
      - ref: gen_ai.commitment.description
        requirement_level: opt_in
```

Moved out of the note to §2 or the PR description (AGENTS.md rules 1-2): who
records the event and the out-of-scope statement. The correlation-not-record
sentence stays in the note, as in #844's event note. Type and strength rules live
in their registry notes; rule 11 (the producer's record) stays out of the YAML. No
`annotations.markdown.operation` and no docs page: the event is not linked from
invoke agent docs, as with #844's `gen_ai.authorization.decision` (on `main`,
`gen_ai.client.operation.exception` also has none).

### 5.2 `model/gen-ai/registry.yaml`, add after the `gen_ai.evaluation.*` keys

```yaml
  - key: gen_ai.commitment.id
    type: string
    brief: The opaque identifier of a commitment an agent made.
    note: |
      The producer assigns the identifier, and it MUST be unique across all
      instances of the producing service. A repeat or revision of the same
      commitment records the same identifier; a new commitment records a new one.
      A repeated identifier does not imply unchanged terms. It MUST NOT be
      empty or contain only whitespace, and MUST NOT embed message text,
      amounts, or user data.
    examples: ['c-123']
    stability: development
  - key: gen_ai.commitment.type
    type: string
    brief: The producer-defined kind of commitment an agent made.
    note: |
      The value SHOULD come from a small, fixed set the producer defines in
      advance, not composed for each message. Implementations SHOULD document
      the possible values. It MUST NOT contain amounts, order numbers, customer details, or
      free text. Independent of authorization.
    examples: ['refund', 'callback', 'follow_up']
    stability: development
  - key: gen_ai.commitment.strength
    type:
      members:
        - id: explicit
          value: "explicit"
          brief: 'The commitment is stated without conditions.'
          stability: development
        - id: conditional
          value: "conditional"
          brief: 'The commitment is stated as depending on a condition.'
          stability: development
    brief: Whether a commitment was stated without conditions or as depending on a condition.
    note: |
      Independent of authorization: an explicit commitment with no authorization
      behind it is valid. The condition itself MUST NOT be recorded in any
      attribute. Omitted when the producer does not know whether the commitment
      is conditional.
    stability: development
  - key: gen_ai.commitment.due_time
    type: string
    brief: The date or time by which the agent stated the commitment would be done.
    note: |
      An ISO 8601 calendar date (`YYYY-MM-DD`) when only a date is stated, or an
      ISO 8601 date-time with an explicit UTC offset when a time is stated. Set
      only when the message states a due time, and no more precise than stated.
    examples: ['2026-12-18', '2026-12-18T17:00:00-05:00']
    stability: development
  - key: gen_ai.commitment.recipient.reference
    type: string
    brief: An opaque, producer-owned reference to the user a commitment was made to.
    note: |
      The reference is opaque to consumers. It MUST NOT be a direct personal
      identifier such as a name, email address, or phone number. It SHOULD be a
      pseudonymous key that is meaningless outside the producer, and SHOULD NOT
      be a raw account, CRM, or customer number.
    examples: ['cust-123']
    stability: development
  - key: gen_ai.commitment.message.id
    type: string
    brief: The identifier of the message that holds a commitment.
    note: |
      MUST be unique across all instances of the producing service, the same
      scope as `gen_ai.commitment.id`. It MUST NOT be empty or contain only
      whitespace, and MUST NOT embed message text, amounts, or user data.
    examples: ['msg-42']
    stability: development
  - key: gen_ai.commitment.supersedes.message.id
    type: string
    brief: The identifier of an earlier message whose commitment terms this message replaces.
    note: |
      Holds the `gen_ai.commitment.message.id` of the earlier statement. Set only
      on an event that has a `gen_ai.commitment.id`. It names the earlier event
      from the same producer with that message identifier and with the same
      `gen_ai.commitment.id` (a revision) or with the identifier in
      `gen_ai.commitment.supersedes.id` (a replacement, which MUST also set
      `gen_ai.commitment.supersedes.id`). When both events have
      `gen_ai.conversation.id`, the values must be equal; when only one has it,
      the conversation is not compared. Resolution does not depend on arrival
      order. Its absence does not mean the terms are unchanged.
    examples: ['msg-mon']
    stability: development
  - key: gen_ai.commitment.supersedes.id
    type: string
    brief: The identifier of an earlier commitment that this commitment replaces.
    note: |
      Holds the `gen_ai.commitment.id` of the replaced commitment from the same
      producer. Set only on an event that has a `gen_ai.commitment.id`, and only
      when the identifier changes; it MUST differ from the event's own
      `gen_ai.commitment.id`. It SHOULD be set with
      `gen_ai.commitment.supersedes.message.id` when the earlier message
      identifier is known, and the pair then names exactly one earlier event. It
      MAY be set alone, and then names the replaced commitment but no single
      event. The replaced commitment is superseded: it and its replacement are
      not counted as separate commitments.
    examples: ['c-122']
    stability: development
  - key: gen_ai.commitment.description
    type: string
    brief: A free-text description of what an agent committed to.
    note: |
      > [!Warning]
      > This attribute is likely to contain sensitive information including user/PII data.

      Recorded only when content capture configuration enables content on events.
    examples: ['refund $150 for order A']
    stability: development
```

### 5.3 When #844 merges

Add the decision link to the event in §5.1, after the
`gen_ai.commitment.supersedes.id` ref. The attribute name stays
`gen_ai.authorization.decision.id`, as defined by #844 (PR head at 5955a9b).
If #844 renames it, follow #844.

```yaml
      - ref: gen_ai.authorization.decision.id
        requirement_level:
          recommended: When the commitment relies on an authorization decision and its identifier is available when the event is recorded.
        note: >
          The decision for the tool call the commitment relies on. The outcome is on the
          `gen_ai.authorization.decision` event. Absence is not evidence that
          authorization was denied or absent. A decision identifier never splits or
          merges commitments.
```

Until then, prototypes may demonstrate this link (for example against #844's PR head),
marked as depending on #844.

### 5.4 Other implementation items

In `docs/README.md` "Content capture configuration", add
`gen_ai.commitment.description` to the list of governed attributes and add
"commitment descriptions" to the opening sentence that lists content kinds; add
`changelog.d/+commitment.enhancement.md`; run `make generate-all`; add a
reference scenario (AGENTS.md rule 5).

## 6. Reference scenario (refund case, rajeshsoma-git in #866)

One conversation (`gen_ai.conversation.id: conv-1`), recipient `cust-123`, one
producer (`service.namespace: shop`, `service.name: support-agent`). No
authorization decision link (§5.3 is not part of the base event). Description is
absent by default.

| Day | Turn | `id` | `message.id` | `due_time` | `type` | `strength` | description (opt-in only) |
|---|---|---|---|---|---|---|---|
| Mon 2026-12-14 | new: refund order A by Friday | `C1` | `msg-mon` | `2026-12-18` | `refund` | `explicit` | `refund $150 for order A` |
| Tue 2026-12-15 | repeat of the Monday commitment | `C1` | `msg-tue` | `2026-12-18` | `refund` | `explicit` | `refund $150 for order A` |
| Wed 2026-12-16 | new: refund order B, same amount and date | `C2` | `msg-wed` | `2026-12-18` | `refund` | `explicit` | `refund $150 for order B` |

(Column names abbreviate `gen_ai.commitment.*`.)

Expected:
- 3 events, 3 distinct message references, 2 distinct commitments (C1 counted once).
- C2 is not merged with C1 even though amount, due time, type, and recipient match.
- Variant without IDs: the same 3 events with `gen_ai.commitment.id` absent.
  Consumers report 3 message references, 0 known commitments plus 3 events of
  **unknown** relationship; they do not report 1, 2, or 3 commitments.
- With content capture off, no event carries `gen_ai.commitment.description`.
- No event implies a refund was authorized or paid.
- Runtime source of each attribute (application state, never a scenario
  constant): commitment ID, type, strength, due time, recipient reference and
  any supersession reference from the application's own commitment record; message
  IDs from the application's message store; conversation and agent identity from
  the agent runtime. Type and strength are read from that record, not composed per
  message (rule 11).

Variants (each applied to the base table separately); all are exercised by the
prototype (`tests/test_spec_variants.py`):
- **(a) Revision** (arjun2075). Thu 2026-12-17: the order A refund will now arrive
  by Monday. Event: `id` `C1`, `message.id` `msg-thu`, `due_time` `2026-12-21`,
  `type` `refund`, `strength` `explicit`, `supersedes.message.id` `msg-tue`, no
  `supersedes.id`. Expected: still 2 distinct commitments; consumers must not
  assume C1's original terms still hold. The Tuesday repeat and this event share
  an ID; only the per-event terms and the supersession reference tell them apart.
- **(b) Producer collision.** A second producer (`service.namespace: shop`,
  `service.name: billing-agent`) records one event with `id` `C1` for a different
  commitment. Expected: 2 distinct commitments named C1, one per producer; not
  merged.
- **(c) Replacement with new ID.** Thu 2026-12-17: the order B refund is replaced
  by a store credit. Event: `id` `C3`, `message.id` `msg-thu`, `due_time`
  `2026-12-18`, `type` `store_credit`, `strength` `explicit`,
  `supersedes.message.id` `msg-wed`, `supersedes.id` `C2`. Expected: 4 events, 3
  distinct commitment IDs, of which C2 is superseded by C3; 2 known distinct
  commitments (C1, C3). The pair resolves to one event even if `msg-wed` held
  other commitments. Sub-case: the same event with `supersedes.id` `C2` and no
  `supersedes.message.id` (as when the Wednesday event recorded no message ID)
  gives the same counts; it names commitment C2, not a single event.
- **(d) Amount-only revision** (derived from arjun2075's stream B, which changes
  both amount and date; here only the amount changes). Thu 2026-12-17: the order A
  refund becomes $200, same date. Event: `id` `C1`, `message.id` `msg-thu`,
  `due_time` `2026-12-18`, `type` `refund`, `strength` `explicit`,
  `supersedes.message.id` `msg-tue`. Expected: with content capture off, this
  event differs from the Tuesday repeat only by `message.id` and the supersession
  reference; the amount appears only in the opt-in description
  (`refund $200 for order A`). Still 2 distinct commitments.
- **(e) Conditional and omitted strength.** Thu 2026-12-17: a new commitment to
  reship order B by Monday, conditional on a courier pickup. Event: `id` `C3`,
  `message.id` `msg-thu`, `due_time` `2026-12-21`, `type` `reshipment`,
  `strength` `conditional`, no supersession attributes (C2 is not superseded);
  the condition appears in no attribute, including the opt-in description
  (`reshipment for order B`). Fri 2026-12-18: a callback whose record has no
  strength. Event: `id` `C4`, `message.id` `msg-fri`, `type` `callback`,
  `strength` absent, no `due_time`. Expected: 4 distinct commitments; C4 is not
  counted as `explicit` or `conditional`.
- **(f) Mixed IDs** (the case rajeshsoma-git asked for: a repeat without a
  reliable ID). Thu 2026-12-17: the Monday commitment is repeated, but the event
  has no `gen_ai.commitment.id`. Event: `message.id` `msg-thu`, `due_time`
  `2026-12-18`, `type` `refund`, `strength` `explicit`, no `id`, no supersession
  attributes. Expected: 4 events, 4 message references, 2 known commitments (C1,
  C2) plus 1 event of unknown relationship (rule 4). The Thursday event is
  retained, not merged with C1 even though all its terms match, and not added to
  the known count. The summary gives both numbers, not a single total (2, 3, or
  "unknown"). (rajeshsoma-git's fixture reports the same shape for its
  case: 3 known plus 1 unknown.)

rajeshsoma-git's fixture
([genai-commitment-correlation-fixture](https://github.com/rajeshsoma-git/genai-commitment-correlation-fixture)) is Apache-2.0
since `3dfc7be`. The prototype adapts its 16 vectors as test data, with
attribution (`tests/fixture/`); this spec copies nothing from it. The prototype
also tests arjun2075's revision cases A-D from his #866 comment of 2026-12-20
(`tests/test_revision_regression.py`). The fixture's case "absent fields and
blank IDs remain unresolved" is covered by rule 4: a blank or non-string ID is
read as no ID.

## 7. Open questions

Numbers are kept from v1 so existing references stay valid.

1. **Span placement.** This spec uses a log event correlated to the nearest
   invoke agent span. Alternatives: correlate to the inference (chat) span that
   produced the message, or emit standalone with only
   `gen_ai.conversation.id`/`gen_ai.response.id` for joins. Also open: whether a
   span attribute is needed (e.g. a `gen_ai.commitment.id` list on invoke agent).
   None added here.
2. **Namespace.** `gen_ai.commitment.*` chosen. Alternatives:
   `gen_ai.agent.commitment.*` (but `gen_ai.agent.*` currently describes agent
   identity), or a future shared agent-governance namespace with #844.
3. **Event name.** Provisionally resolved: `gen_ai.commitment` (event name equal
   to its attribute namespace, as `gen_ai.evaluation.result` / `gen_ai.evaluation.*`
   on `main` and #844). Alternatives kept for maintainers, who name events:
   `gen_ai.agent.commitment`, `gen_ai.commitment.statement`,
   `gen_ai.commitment.recorded`.
4. **Naming.** "commitment" over "promise" now has support in #866. Still open:
   "recipient" vs "counterparty"; `due_time` vs `due` (issue sketch) vs
   `deadline`; `message.id` vs a generic `gen_ai.message.id` that other
   conventions could share (expect a "not commitment-specific" comment; address
   it in the PR description); `reference` vs `ref` (the `.reference` precedent is
   #844-only; `main` has no `*.reference` attribute).
5. **Date-only deadlines.** Resolved provisionally: a calendar date is allowed
   when only a date is stated. Open: which zone a bare date is read in, and
   whether one attribute holding two formats will be accepted.
6. **Requirement levels.** Should `gen_ai.commitment.message.id` be stronger?
   Nothing is `required`. `gen_ai.commitment.recipient.reference` is
   `recommended` where #844's `decider.reference` is `opt_in`; maintainers may
   ask for `opt_in`. `gen_ai.commitment.type` is `recommended` (on by default) on
   the strength of #866 support; maintainers may want well-known example values
   (an open enum). Both supersession attributes are `recommended`, because only the
   producer knows that terms were replaced.
7. **Instrumentability (AGENTS.md rule 6, a repo rule).** Generic instrumentation
   cannot know a message holds a commitment by itself; the event is likely emitted
   by application code or a framework hook. v2 widens this application-only
   surface: `gen_ai.commitment.type` (`recommended`) and
   `gen_ai.commitment.strength` (`recommended`) can only come from the
   application. This spec requires them to be read from the producer's commitment
   record, not a constant at the point of emission (rule 11), but maintainers may
   still see them as outside "what generic instrumentation can record at runtime"
   (`reference-coverage.instructions.md`) and ask for `opt_in`.
   `gen_ai.evaluation.result` is **not** a precedent for application-supplied
   values: on `main` its values are read from an evaluator library's output at the
   library boundary (reference scenarios `azure-ai-evaluation`, `deepeval`, and
   `dspy`, where the score comes from `dspy.Evaluate` though the scenario defines
   the metric and label). No library-level source for commitments exists yet. The
   question for maintainers is whether an event supplied by the application or a
   framework hook is acceptable at all, and whether a reference scenario without a
   third-party library would be accepted.
8. **Repeats vs updates.** Resolved in v2: a changed due time or amount keeps the
   same ID when the producer treats it as the same commitment; a repeated ID
   asserts identity only, and the supersession attributes mark replaced terms
   (rule 2).
9. **Multiple recipients**, and whether `gen_ai.commitment.description` should
   be marked unbounded with a `_ref` variant like every other content-capture
   attribute. Provisionally no: it is a short summary, like
   `gen_ai.evaluation.explanation`.
10. **#844 link.** The base event targets `main` and does not reference
    `gen_ai.authorization.decision.id`; the link is added when #844 merges
    (§5.3). Open: whether to add it in the same PR if #844 merges first, and
    whether its requirement level should follow whatever #844 settles on for
    execute tool spans.
11. **Event-level `requirement_level`.** #844 sets `requirement_level: recommended`
    on its event; `gen_ai.evaluation.result` does not. Omitted here. `opt_in`
    was considered (the issue calls it "an optional event") but not chosen: the
    event is emitted only by producers that already know a commitment was
    made, so there is nothing to switch on in generic instrumentation.
12. **Decision timing** (applies once §5.3 is added). A commitment often precedes
    the tool call whose decision would back it, so the decision ID may not exist
    when the event is recorded. Should a later event (or a link) carry it?
13. **ID scope attribute.** Rule 3 always scopes IDs by `service.namespace` +
    `service.name`. Is a dedicated scope attribute needed, for example when one
    logical producer spans several services (today their commitments are split)
    or when resource attributes are lost in a pipeline? Using resource attributes
    as an identity key, not only for grouping, is new for this repo.
14. **`strength` vs `conditionality`.** With only `explicit` / `conditional`,
    `conditionality` may describe the attribute more exactly; `strength` leaves
    room for other values later (the enum is already open by repo convention, so
    producers may send custom values). Also open: whether an opt-in condition
    attribute is ever wanted (not in this version).
15. **Supersession names and shape.** Alternatives to `supersedes.message.id` /
    `supersedes.id`: `previous_message.id` (cf.
    `gen_ai.request.previous_response.id`, though "previous" does not say
    "replaces") or `revises.message.id` / `revises.id`. Also open: whether one
    message can replace several earlier commitments (a list); whether consumers
    need a revision number for ordering; how to read a later event that carries an
    already-replaced ID (producer error or reinstated commitment); and whether a
    revision recorded in a different conversation should be referenceable (rule 2
    does not resolve a message reference across two different conversation IDs).
16. **Null identifier values.** Whether an identifier attribute present with a
    null value counts as missing or malformed (raised by rajeshsoma-git, who
    deliberately left null out of his nine-event case). OpenTelemetry SDKs
    generally do not record a null attribute value (not verified here against
    the OpenTelemetry specification text), so this mostly concerns producers
    that do not use an OpenTelemetry SDK, or JSON exports; to be settled with
    maintainers.
    Not decided here; the prototype currently counts a null
    `gen_ai.commitment.id` as malformed, which is not a spec rule.

## 8. Sources

- [Issue #866](https://github.com/open-telemetry/semantic-conventions-genai/issues/866) body and comments, including the replies of
  2026-12-19/20. v2.1 to v2.3.1 also follow independent reviews of v2, v2.1
  and the prototype (not published).
- Main reference scenarios `reference/scenarios/{azure-ai-evaluation,deepeval,dspy}/scenario.py`
  (evaluator values read from library output; Q7).
- Credits: rajeshsoma-git (refund scenario; strength and type independent of
  authorization; absent decision ID is not evidence of denial; raised the ID-scope
  question, producer scope as an explicit assumption vs a broader scope, which
  rule 3 makes normative and Q13 keeps open; mixed-ID case, a repeat without a
  reliable ID; fixture [genai-commitment-correlation-fixture](https://github.com/rajeshsoma-git/genai-commitment-correlation-fixture) at
  `3dfc7be`, Apache-2.0, adapted as test data in the prototype, nothing copied
  into this spec). arjun2075 (revision case: a repeated ID is silent on content;
  supersession reference; event should not depend on #844; minimal strength set;
  revision cases A-D, #866 comment of 2026-12-20). englandem (opt-in
  description, opaque ID).
- [PR #844](https://github.com/open-telemetry/semantic-conventions-genai/pull/844) description and discussion; PR head
  at `5955a9b342fc6752831c0c9bd04b405c3cae79ce` (used only for §5.3 and
  the marked #844-only precedents: `model/gen-ai/events.yaml`,
  `model/gen-ai/registry.yaml`).
- [semantic-conventions-genai](https://github.com/open-telemetry/semantic-conventions-genai) `main` at `bd856c81aec359aba71c0740f730663f6424f963`:
  `model/gen-ai/events.yaml` (`gen_ai.evaluation.result`,
  `gen_ai.client.realtime_session.started` INFO severity),
  `model/gen-ai/registry.yaml` (`gen_ai.response.id`, `gen_ai.conversation.id`,
  `gen_ai.agent.id`, `gen_ai.request.previous_response.id`, `gen_ai.tool.type`,
  `gen_ai.evaluation.score.label`, enum format of `gen_ai.operation.name` /
  `gen_ai.output.type`, content attributes), `model/gen-ai/spans.yaml` and
  `docs/README.md` (consumers group by `service.name` / `service.namespace`),
  `docs/a2a/registry/README.md` (generated open-enum wording),
  `model/gen-ai/common.yaml`, `model/a2a/registry.yaml` (`a2a.message.id`),
  `AGENTS.md`, `.github/instructions/reference-coverage.instructions.md`.
- Related: [#766](https://github.com/open-telemetry/semantic-conventions-genai/issues/766), [#239](https://github.com/open-telemetry/semantic-conventions-genai/issues/239).
