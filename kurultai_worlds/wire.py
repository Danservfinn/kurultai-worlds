"""Protocol v1: newline-delimited JSON over local stdio.

A responder in another language needs a contract that is small enough to
implement in an afternoon and strict enough that an implementation which
almost works is refused rather than half-believed. Everything here is about
the second half of that sentence.

One frame per line, UTF-8, no embedded newlines. Every frame carries the
session, the turn and a sequence number, so a reply that arrives for the
wrong turn is detectable rather than plausible. Each direction numbers its
own frames: a single shared space looks tidier and makes the host's own
reply collide with the client's, which is a duplicate the protocol then has
to refuse for no reason. Versions are negotiated, not
assumed: a client speaking a different major is refused, because guessing
what it meant is how two systems come to disagree silently.

What is refused, and why each one matters:

* an oversized frame — a client that can make the host allocate without bound
  is a client that can stop the host
* a duplicate sequence with different content — the second one is either a
  retry or a lie, and the host cannot tell which
* a reply correlated to a turn that is over — a late effect applied anyway is
  the gateway's idempotency problem all over again, one layer up
* a malformed frame — parsed leniently, it becomes whatever the parser
  guessed
* an unknown capability — answered as unsupported, never by falling back to
  something live

A subprocess is not isolation. It is a boundary, and the limits here are what
make it one: time, frame size, frame count, and a refusal to pass any path,
URL or code across it.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from app.generation8.model import digest


class ContractError(ValueError):
    """An invalid frame or unsupported protocol version."""


#: major.minor. A different major is refused; a higher minor is accepted and
#: its extras ignored, which is what makes adding a field safe.
PROTOCOL = "1.0"

#: Hard ceilings. A client cannot raise them and the host does not negotiate
#: them: a limit a peer can move is not a limit.
MAX_FRAME_BYTES = 256 * 1024
MAX_FRAMES_PER_SESSION = 4096
MAX_TURN_SECONDS = 30.0


class Kind(StrEnum):
    """Every frame type. A frame of any other kind is refused."""

    HELLO = "hello"  # client -> host, once, first
    WELCOME = "welcome"  # host -> client, once
    OBSERVATION = "observation"  # host -> client
    REPLY = "reply"  # client -> host
    TOOL_REQUEST = "tool_request"  # client -> host, inside a reply's turn
    TOOL_RESULT = "tool_result"  # host -> client
    DECISION = "decision"  # client -> host
    CANCEL = "cancel"  # host -> client
    STATUS = "status"  # host -> client, terminal
    ERROR = "error"  # either way, terminal for the frame


class Reason(StrEnum):
    """Why a frame was refused. Named so a client can act on it."""

    OVERSIZED = "frame_too_large"
    MALFORMED = "frame_not_valid_json"
    UNKNOWN_KIND = "unknown_frame_kind"
    BAD_VERSION = "incompatible_protocol_major"
    OUT_OF_SEQUENCE = "sequence_out_of_order"
    DUPLICATE_CHANGED = "duplicate_sequence_with_changed_content"
    LATE = "reply_for_a_turn_that_is_over"
    TOO_MANY = "frame_budget_exhausted"
    UNSUPPORTED = "capability_not_supported"
    NO_HELLO = "first_frame_was_not_hello"
    FORBIDDEN_FIELD = "frame_carried_a_path_url_or_code"


class ProtocolError(ContractError):
    """The peer broke the contract. Carries the reason, not just a message."""

    def __init__(self, reason: Reason, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else str(reason))
        self.reason = reason
        self.detail = detail


#: Keys a frame may never carry. A packet that can name a filesystem path, a
#: URL or a blob of code turns a data channel into a code channel.
FORBIDDEN_KEYS: frozenset[str] = frozenset(
    {
        "path",
        "file",
        "filename",
        "url",
        "uri",
        "endpoint",
        "code",
        "script",
        "command",
        "argv",
        "env",
        "cwd",
        "import",
        "module",
        "eval",
        "exec",
    }
)


@dataclass(frozen=True)
class Frame:
    """One line of the conversation."""

    kind: Kind
    session: str
    turn: int
    sequence: int
    body: Mapping[str, Any] = field(default_factory=dict)
    protocol: str = PROTOCOL

    def encode(self) -> str:
        """One line, canonical, no newlines inside."""
        line = json.dumps(
            {
                "protocol": self.protocol,
                "kind": str(self.kind),
                "session": self.session,
                "turn": self.turn,
                "sequence": self.sequence,
                "body": dict(self.body),
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        if "\n" in line:  # pragma: no cover - json never emits a raw newline
            raise ProtocolError(Reason.MALFORMED, "newline inside a frame")
        return line

    @property
    def body_digest(self) -> str:
        return digest(dict(self.body))


def _check_forbidden(body: Any, *, where: str = "body") -> None:
    """Refuse a path, URL or code anywhere in the frame, however deep."""
    if isinstance(body, Mapping):
        for key, value in body.items():
            if str(key).lower() in FORBIDDEN_KEYS:
                raise ProtocolError(Reason.FORBIDDEN_FIELD, f"{where}.{key}")
            _check_forbidden(value, where=f"{where}.{key}")
    elif isinstance(body, (list, tuple)):
        for index, value in enumerate(body):
            _check_forbidden(value, where=f"{where}[{index}]")


def decode(line: str) -> Frame:
    """Parse one line, strictly. A lenient parser invents the message."""
    raw = line.encode("utf-8")
    if len(raw) > MAX_FRAME_BYTES:
        raise ProtocolError(Reason.OVERSIZED, f"{len(raw)} bytes")
    try:
        payload = json.loads(line)
    except ValueError as error:
        raise ProtocolError(Reason.MALFORMED, str(error)) from None
    if not isinstance(payload, dict):
        raise ProtocolError(Reason.MALFORMED, "a frame must be an object")
    version = str(payload.get("protocol", ""))
    if version.split(".")[0] != PROTOCOL.split(".")[0]:
        raise ProtocolError(Reason.BAD_VERSION, version or "missing")
    kind = str(payload.get("kind", ""))
    if kind not in {str(k) for k in Kind}:
        raise ProtocolError(Reason.UNKNOWN_KIND, kind or "missing")
    body = payload.get("body", {})
    if not isinstance(body, dict):
        raise ProtocolError(Reason.MALFORMED, "body must be an object")
    _check_forbidden(body)
    try:
        turn = int(payload["turn"])
        sequence = int(payload["sequence"])
    except (KeyError, TypeError, ValueError):
        raise ProtocolError(
            Reason.MALFORMED, "every frame needs a turn and a sequence"
        ) from None
    return Frame(
        kind=Kind(kind),
        session=str(payload.get("session", "")),
        turn=turn,
        sequence=sequence,
        body=body,
        protocol=version,
    )


@dataclass
class Session:
    """The host's side of one conversation, and what it will not allow."""

    session: str
    capabilities: frozenset[str] = frozenset({"respond", "tools", "cancel"})
    #: Inbound sequence -> body digest. Only the peer's numbering; the host
    #: counts its own separately, because the two directions are two streams.
    seen: dict[int, str] = field(default_factory=dict)
    sent: int = 0
    frames: int = 0
    turn: int = 0
    closed: bool = False
    greeted: bool = False
    #: Every frame, in order, with its digest. The normalised trace: what a
    #: second-language client is compared against.
    trace: list[dict[str, Any]] = field(default_factory=list)

    def record(self, frame: Frame, *, direction: str) -> None:
        self.trace.append(
            {
                "direction": direction,
                "kind": str(frame.kind),
                "turn": frame.turn,
                "sequence": frame.sequence,
                "body_digest": frame.body_digest,
            }
        )

    def accept(self, frame: Frame) -> Frame:
        """Check an incoming frame against every rule, or refuse it."""
        self.frames += 1
        if self.frames > MAX_FRAMES_PER_SESSION:
            raise ProtocolError(Reason.TOO_MANY, str(self.frames))
        if not self.greeted and frame.kind is not Kind.HELLO:
            raise ProtocolError(Reason.NO_HELLO, str(frame.kind))
        if frame.kind is Kind.HELLO:
            self.greeted = True
            asked = frozenset(frame.body.get("capabilities", ()))
            unknown = asked - self.capabilities
            if unknown:
                raise ProtocolError(Reason.UNSUPPORTED, ",".join(sorted(unknown)))
        previous = self.seen.get(frame.sequence)
        if previous is not None:
            if previous != frame.body_digest:
                raise ProtocolError(
                    Reason.DUPLICATE_CHANGED, f"sequence {frame.sequence}"
                )
            # An identical retry is the one duplicate that is safe: it is the
            # same message arriving twice, which a flaky pipe will do.
            return frame
        if self.seen and frame.sequence <= max(self.seen):
            raise ProtocolError(
                Reason.OUT_OF_SEQUENCE,
                f"{frame.sequence} after {max(self.seen)}",
            )
        if frame.kind in (Kind.REPLY, Kind.TOOL_REQUEST, Kind.DECISION):
            if self.closed:
                raise ProtocolError(Reason.LATE, f"turn {frame.turn}")
            if frame.turn != self.turn:
                raise ProtocolError(
                    Reason.LATE, f"turn {frame.turn}, host is on {self.turn}"
                )
        self.seen[frame.sequence] = frame.body_digest
        self.record(frame, direction="in")
        return frame

    def welcome(self) -> Frame:
        return Frame(
            kind=Kind.WELCOME,
            session=self.session,
            turn=self.turn,
            sequence=self._next(),
            body={
                "capabilities": sorted(self.capabilities),
                "limits": {
                    "max_frame_bytes": MAX_FRAME_BYTES,
                    "max_frames": MAX_FRAMES_PER_SESSION,
                    "max_turn_seconds": MAX_TURN_SECONDS,
                },
                "schema_digest": schema_digest(),
            },
        )

    def _next(self) -> int:
        """The host's own next sequence, in the host's own space."""
        self.sent += 1
        return self.sent

    def send(self, kind: Kind, body: Mapping[str, Any]) -> Frame:
        frame = Frame(
            kind=kind,
            session=self.session,
            turn=self.turn,
            sequence=self._next(),
            body=dict(body),
        )
        self.record(frame, direction="out")
        return frame

    def normalised_trace(self) -> list[dict[str, Any]]:
        """The trace with nothing host-specific in it.

        Session ids and wall times differ between two runs of the same
        conversation and say nothing about whether the clients agree, so they
        are not in here. What is left is the shape: who said what kind of
        thing, in which turn, with which content.
        """
        return [
            {
                "direction": row["direction"],
                "kind": row["kind"],
                "turn": row["turn"],
                "body_digest": row["body_digest"],
            }
            for row in self.trace
        ]


def schema_digest() -> str:
    """A digest of the frame contract, so both ends can check they agree."""
    return digest(
        {
            "protocol": PROTOCOL,
            "kinds": sorted(str(k) for k in Kind),
            "reasons": sorted(str(r) for r in Reason),
            "forbidden": sorted(FORBIDDEN_KEYS),
            "limits": [MAX_FRAME_BYTES, MAX_FRAMES_PER_SESSION, MAX_TURN_SECONDS],
        }
    )
