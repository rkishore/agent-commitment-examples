"""OpenTelemetry wiring and the explicit `gen_ai.commitment` emitter.

Prototype for issue #866 (open-telemetry/semantic-conventions-genai).
Names follow the provisional SPEC v2.3 in docs/SPEC.md (development stability,
not adopted).

There is no detector here. The application already knows that a message holds
a commitment and calls `emit_commitment` for it, passing its own record of that
commitment (SPEC v2.3 rule 11).
"""

from __future__ import annotations

import io
import json
import os
import re
import sys
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import IO, Iterator, Mapping

from opentelemetry import trace
from opentelemetry.logs import Logger, SeverityNumber
from opentelemetry.sdk.logs import LoggerProvider, ReadableLogRecord
from opentelemetry.sdk.logs.export import (
    ConsoleLogRecordExporter,
    SimpleLogRecordProcessor,
)
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

# ---- Names (SPEC v2.3 section 3; verbatim) ------------------------------------

COMMITMENT_EVENT = "gen_ai.commitment"
COMMITMENT_ID = "gen_ai.commitment.id"
COMMITMENT_TYPE = "gen_ai.commitment.type"
COMMITMENT_STRENGTH = "gen_ai.commitment.strength"
COMMITMENT_DUE_TIME = "gen_ai.commitment.due_time"
COMMITMENT_RECIPIENT_REFERENCE = "gen_ai.commitment.recipient.reference"
COMMITMENT_MESSAGE_ID = "gen_ai.commitment.message.id"
COMMITMENT_SUPERSEDES_MESSAGE_ID = "gen_ai.commitment.supersedes.message.id"
COMMITMENT_SUPERSEDES_ID = "gen_ai.commitment.supersedes.id"
COMMITMENT_DESCRIPTION = "gen_ai.commitment.description"

# gen_ai.commitment.strength enum members (SPEC v2.3 section 5.2).
STRENGTH_VALUES = {"explicit", "conditional"}

# Resource attributes that identify the producer for ID scope (SPEC v2.3 rule 3).
SERVICE_NAMESPACE = "service.namespace"
SERVICE_NAME = "service.name"

# GenAI registry attributes reused on the event and spans.
RESPONSE_ID = "gen_ai.response.id"
CONVERSATION_ID = "gen_ai.conversation.id"
AGENT_ID = "gen_ai.agent.id"
AGENT_NAME = "gen_ai.agent.name"
AGENT_INVOCATION_ROOT = "gen_ai.agent.invocation.root"
OPERATION_NAME = "gen_ai.operation.name"
TOOL_NAME = "gen_ai.tool.name"
TOOL_CALL_ID = "gen_ai.tool.call.id"

# From PR #844 (https://github.com/open-telemetry/semantic-conventions-genai/pull/844,
# PR head at 5955a9b). Depends on #844; not part of the base
# commitment event. Used only by scenario 3 (SPEC v2.3 section 5.3).
AUTHORIZATION_DECISION_EVENT = "gen_ai.authorization.decision"
AUTHORIZATION_DECISION_ID = "gen_ai.authorization.decision.id"
AUTHORIZATION_DECISION_OUTCOME = "gen_ai.authorization.decision.outcome"
AUTHORIZATION_DECIDER_TYPE = "gen_ai.authorization.decider.type"

# ---- Content capture (docs/README.md "Content capture configuration") -------

CAPTURE_CONTENT_ENV = "OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT"
CAPTURE_VALUES = {"NO_CONTENT", "SPAN_ONLY", "EVENT_ONLY", "SPAN_AND_EVENT"}


def capture_content_mode(value: str | None = None) -> str:
    """Return the content capture mode. Default NO_CONTENT.

    Parsed case-insensitively, as the repo's docs say. Unknown values fall
    back to NO_CONTENT (fail closed).
    """
    raw = value if value is not None else os.environ.get(CAPTURE_CONTENT_ENV, "")
    mode = raw.strip().upper()
    return mode if mode in CAPTURE_VALUES else "NO_CONTENT"


def content_on_events(mode: str) -> bool:
    """SPEC v2.3 rule 7: description only with EVENT_ONLY or SPAN_AND_EVENT."""
    return mode in {"EVENT_ONLY", "SPAN_AND_EVENT"}


_DATE = r"\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])"
_TIME = r"([01]\d|2[0-3]):[0-5]\d(:[0-5]\d(\.\d+)?)?"
_OFFSET = r"(Z|[+-]([01]\d|2[0-3]):[0-5]\d)"
DATE_RE = re.compile(rf"^{_DATE}$")
DATETIME_RE = re.compile(rf"^{_DATE}T{_TIME}{_OFFSET}$")


def is_valid_due_time(value: str) -> bool:
    """SPEC v2.3 rule 10: `YYYY-MM-DD`, or a date-time with offset or Z.

    Shape is checked by regex (same as the schema), then the value is parsed so
    impossible dates such as 2026-02-30 are rejected.
    """
    try:
        if DATE_RE.match(value):
            date.fromisoformat(value)
            return True
        if DATETIME_RE.match(value):
            return datetime.fromisoformat(value).tzinfo is not None
    except ValueError:
        return False
    return False


# Attributes that hold identifiers. SPEC v2.3 rule 4: a value that is not a
# string, is empty or contains only whitespace is not an identifier.
IDENTIFIER_KEYS = (COMMITMENT_ID, COMMITMENT_MESSAGE_ID, COMMITMENT_SUPERSEDES_ID,
                   COMMITMENT_SUPERSEDES_MESSAGE_ID)


def is_identifier(value: object) -> bool:
    """SPEC v2.3 rules 3-4: a non-empty string that is not only whitespace.

    Values are compared exactly as recorded; nothing is trimmed or folded.
    """
    return isinstance(value, str) and value.strip() != ""


def ns(iso: str) -> int:
    """ISO 8601 date-time with offset -> Unix nanoseconds."""
    return int(datetime.fromisoformat(iso).timestamp() * 1_000_000_000)


# ---- Pipeline ---------------------------------------------------------------


@dataclass
class Pipeline:
    """A tracer and a logger whose output is exported as JSON lines.

    `log_lines` holds what the console log exporter wrote, so tests read the
    exported bytes rather than in-process objects.
    """

    tracer: trace.Tracer
    logger: Logger
    capture_mode: str
    _log_buffer: io.StringIO
    _span_buffer: io.StringIO
    _providers: tuple = field(repr=False, default=())

    def exported_records(self) -> list[dict]:
        return [json.loads(l) for l in self._log_buffer.getvalue().splitlines() if l]

    def exported_spans(self) -> list[dict]:
        return [json.loads(l) for l in self._span_buffer.getvalue().splitlines() if l]

    def exported_text(self) -> str:
        return self._log_buffer.getvalue() + self._span_buffer.getvalue()

    def shutdown(self) -> None:
        for p in self._providers:
            p.shutdown()


class _Tee(io.StringIO):
    """Writes to an in-memory buffer and, optionally, to a real stream."""

    def __init__(self, echo: IO | None):
        super().__init__()
        self._echo = echo

    def write(self, s: str) -> int:
        if self._echo is not None:
            self._echo.write(s)
        return super().write(s)


def _log_line(record: ReadableLogRecord) -> str:
    return record.to_json(indent=None) + "\n"


def _span_line(span: ReadableSpan) -> str:
    return span.to_json(indent=None) + "\n"


@contextmanager
def pipeline(capture: str | None = None, echo: IO | None = None, *,
             service_name: str | None = None,
             service_namespace: str | None = None) -> Iterator[Pipeline]:
    """Build a private tracer/logger pair (no global state) for one scenario.

    `service_name` / `service_namespace` go on the resource and identify the
    producer that scopes `gen_ai.commitment.id` (SPEC v2.3 rule 3). Without
    `service_name` the SDK default (`unknown_service...`) applies, which the
    summariser treats as an unidentifiable producer.

    `echo` additionally writes each exported log record and span to a stream
    (the scenario scripts pass sys.stdout). Spans are written when they end,
    so they follow the events recorded inside them.
    """
    # SPEC v2.3 rule 3: an empty or whitespace-only service.name does not
    # identify a producer, so it is refused rather than recorded.
    for label, value in (("service_name", service_name), ("service_namespace", service_namespace)):
        if value is not None and not is_identifier(value):
            raise ValueError(f"{label} must be a non-blank string or None: {value!r}")
    res_attrs = {}
    if service_namespace:
        res_attrs[SERVICE_NAMESPACE] = service_namespace
    if service_name:
        res_attrs[SERVICE_NAME] = service_name
    resource = Resource.create(res_attrs)
    log_buf, span_buf = _Tee(echo), _Tee(echo)
    tp = TracerProvider(resource=resource)
    tp.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter(out=span_buf, formatter=_span_line)))
    lp = LoggerProvider(resource=resource)
    lp.add_log_record_processor(
        SimpleLogRecordProcessor(ConsoleLogRecordExporter(out=log_buf, formatter=_log_line))
    )
    p = Pipeline(
        tracer=tp.get_tracer("commitment_examples"),
        logger=lp.get_logger("commitment_examples"),
        capture_mode=capture_content_mode(capture),
        _log_buffer=log_buf,
        _span_buffer=span_buf,
        _providers=(lp, tp),
    )
    try:
        yield p
    finally:
        p.shutdown()


@contextmanager
def invoke_agent(p: Pipeline, *, agent_name: str, agent_id: str | None,
                 conversation_id: str, at: str, end: str | None = None) -> Iterator[trace.Span]:
    """The in-process `invoke_agent` span (`gen_ai.invoke_agent.internal`)
    that commitment events are correlated to.

    It runs from `at` to `end` (default: `at` + 2 s). Callers keep every event
    and child span inside that window. `gen_ai.provider.name` is not set: the
    internal agent span does not require it (only `gen_ai.client.invoke_agent`
    does), and these examples have no model provider.
    """
    span = p.tracer.start_span(
        f"invoke_agent {agent_name}",
        kind=trace.SpanKind.INTERNAL,
        start_time=ns(at),
        attributes={
            OPERATION_NAME: "invoke_agent",
            AGENT_NAME: agent_name,
            **({AGENT_ID: agent_id} if agent_id else {}),
            CONVERSATION_ID: conversation_id,
            AGENT_INVOCATION_ROOT: True,
        },
    )
    with trace.use_span(span, end_on_exit=False):
        yield span
    span.end(end_time=ns(end) if end else ns(at) + 2_000_000_000)


# ---- Emitters ---------------------------------------------------------------


# Fields of an application commitment record that the emitter reads. A record
# is the application's own state for one commitment (the record that owns its
# ID); it may hold other application fields, which are ignored. A field that is
# absent or None is omitted from the event, never defaulted.
RECORD_FIELDS = {
    "id": COMMITMENT_ID,
    "type": COMMITMENT_TYPE,
    "strength": COMMITMENT_STRENGTH,
    "due_time": COMMITMENT_DUE_TIME,
    "recipient_reference": COMMITMENT_RECIPIENT_REFERENCE,
    "supersedes_message_id": COMMITMENT_SUPERSEDES_MESSAGE_ID,
    "supersedes_id": COMMITMENT_SUPERSEDES_ID,
}


def emit_commitment(
    p: Pipeline,
    record: Mapping[str, str | None],
    *,
    at: str,
    message_id: str | None = None,
    decision_id: str | None = None,
    response_id: str | None = None,
    conversation_id: str | None = None,
    agent_id: str | None = None,
    agent_name: str | None = None,
) -> None:
    """Record one `gen_ai.commitment` log event (SPEC v2.3 section 2).

    Called once per commitment stated in an agent turn, new, repeated or
    revised, inside the enclosing invoke_agent span so the SDK stamps its trace
    and span ids. `at` is when the message holding the commitment was produced.

    `record` is the application's own commitment record. The commitment ID,
    type, strength, due time, recipient reference, supersession references and
    description are read from it, never passed per call (SPEC v2.3 rule 11 and
    section 6, "Runtime source of each attribute"). The message ID comes from
    the application's message store, and conversation and agent identity from
    the agent runtime; those are the keyword arguments. Absent values are
    omitted, not defaulted. Each event carries the terms as stated in its own
    message: a repeated ID asserts identity only, not unchanged terms (SPEC v2.3
    rule 2). The description is dropped unless content capture enables events
    (rule 7).

    Strength (`explicit` / `conditional`) describes how the commitment was
    stated and is independent of authorization (rule 6). A record without it
    gives an event without it. There is no field for the condition: it is never
    recorded.

    Supersession (rule 2): a revision keeps the ID and sets only
    `supersedes_message_id`; a replacement under a new ID sets `supersedes_id`
    and, when the earlier message ID is known, `supersedes_message_id` too
    (`supersedes_id` MAY be set alone). The emitter rejects either supersession
    field on a record without an ID, and a `supersedes_id` equal to the
    record's own ID. It cannot tell from one record whether a
    `supersedes_message_id` without `supersedes_id` is a revision or a new-ID
    replacement that is missing `supersedes_id`; the application's record
    decides that, so the emitter does not check it.

    Identifiers (SPEC v2.3 rule 4): the commitment ID, `message_id` and both
    supersession references must be non-empty strings that are not only
    whitespace. The emitter refuses any other value instead of recording it;
    None still means absent. Values are recorded exactly as given.

    `decision_id` (`gen_ai.authorization.decision.id`) depends on #844 and is
    not part of the base event (SPEC v2.3 section 5.3). It is an optional extra
    attribute used only by scenario 3. Its absence says nothing about whether
    the commitment was authorized.
    """
    values = {k: record.get(k) for k in RECORD_FIELDS}
    for label, value in (("id", values["id"]), ("supersedes_id", values["supersedes_id"]),
                         ("supersedes_message_id", values["supersedes_message_id"]),
                         ("message_id", message_id)):
        if value is not None and not is_identifier(value):
            raise ValueError(f"{label} must be a non-blank string or None (rule 4): {value!r}")
    due_time, strength = values["due_time"], values["strength"]
    if due_time is not None and not is_valid_due_time(due_time):
        raise ValueError(f"due_time must be YYYY-MM-DD or a date-time with offset: {due_time!r}")
    if strength is not None and strength not in STRENGTH_VALUES:
        raise ValueError(f"strength must be one of {sorted(STRENGTH_VALUES)}: {strength!r}")
    if values["id"] is None and (values["supersedes_id"] is not None
                                 or values["supersedes_message_id"] is not None):
        raise ValueError("supersession fields are set only on a record with an ID (rule 2)")
    if values["supersedes_id"] is not None and values["supersedes_id"] == values["id"]:
        raise ValueError("supersedes_id must differ from the record's own ID; a revision omits it (rule 2)")
    attrs: dict[str, str] = {}

    def put(key: str, value: str | None) -> None:
        if value is not None:
            attrs[key] = value

    for field_name, key in RECORD_FIELDS.items():
        put(key, values[field_name])
    put(COMMITMENT_MESSAGE_ID, message_id)
    put(AUTHORIZATION_DECISION_ID, decision_id)
    put(RESPONSE_ID, response_id)
    put(CONVERSATION_ID, conversation_id)
    put(AGENT_ID, agent_id)
    put(AGENT_NAME, agent_name)
    if content_on_events(p.capture_mode):
        put(COMMITMENT_DESCRIPTION, record.get("description"))

    p.logger.emit(
        event_name=COMMITMENT_EVENT,
        timestamp=ns(at),
        severity_number=SeverityNumber.INFO,
        attributes=attrs,
    )


def emit_authorization_decision(
    p: Pipeline,
    *,
    at: str,
    decision_id: str,
    outcome: str,
    tool_name: str,
    decider_type: str,
    tool_call_id: str | None = None,
) -> None:
    """Record a minimal #844 `gen_ai.authorization.decision` event.

    Depends on #844; not part of the base commitment event. Used only by
    scenario 3 to demonstrate the optional link of SPEC v2.3 section 5.3.

    Only #844's required attributes plus `gen_ai.tool.call.id`. Names from
    `model/gen-ai/events.yaml` / `registry.yaml` of PR #844
    (https://github.com/open-telemetry/semantic-conventions-genai/pull/844) at
    its head 5955a9b.
    """
    attrs = {
        AUTHORIZATION_DECISION_ID: decision_id,
        AUTHORIZATION_DECISION_OUTCOME: outcome,
        TOOL_NAME: tool_name,
        AUTHORIZATION_DECIDER_TYPE: decider_type,
    }
    if tool_call_id:
        attrs[TOOL_CALL_ID] = tool_call_id
    p.logger.emit(
        event_name=AUTHORIZATION_DECISION_EVENT,
        timestamp=ns(at),
        severity_number=SeverityNumber.INFO,
        attributes=attrs,
    )


def print_header(title: str, p: Pipeline, out: IO = sys.stdout) -> None:
    out.write(f"# {title}\n# content capture: {p.capture_mode}\n")
