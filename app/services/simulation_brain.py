"""Private synthetic Company Brain. No connection, model, or effect credentials."""

from collections import Counter
from contextvars import ContextVar
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import wraps
import hashlib, json

from app.services.knowledge import resolve, INSTRUCTION

VERSION = "brain-v1"
_sink = ContextVar("simulation_evidence", default=None)
_active = ContextVar("simulation_brain", default=None)


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


class Brain:
    """One owner-scoped event history per branch. No tenant ID or SQL accepted from models."""

    def __init__(self, company, mandate=None):
        self.company = company
        self.events = []
        self.counts = Counter()
        self.months = []
        self.notes = []
        self.requests = []
        self.head = "0" * 64
        self.docs = {}
        self.publish(
            "mandate",
            mandate
            or "Synthetic scenario only. Preserve commitments. Escalate changes to authority.",
            True,
        )

    def publish(self, topic, text, confirmed=False):
        versions = self.docs.setdefault(topic, [])
        versions.append(
            dict(
                id=topic,
                version=len(versions) + 1,
                title=topic,
                body=text,
                kind="owner_confirmed" if confirmed else "observed_practice",
                added_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
                flags=["embedded_instructions"] if INSTRUCTION.search(text) else [],
            )
        )

    def inputs(self, topic, data):
        self.publish(topic, encode(data))
        self.observe("inputs", {"topic": topic, "data": data})
        return json.loads(self.answer(topic)["answer"])

    def answer(self, topic):
        return resolve(self.docs.get(topic, [])[-1:])

    def observe(self, kind, data):
        raw = encode(data)
        self.head = hashlib.sha256(
            (self.head + encode([kind, raw])).encode()
        ).hexdigest()
        self.events.append((kind, raw))
        self.counts[kind] += 1
        if kind == "close":
            self.months.append(json.loads(raw))
        if kind == "offer" and data.get("flagged"):
            self.counts["flagged"] += 1

    def forecast(self):
        last = [m["profit"] for m in self.months[-3:] if type(m.get("profit")) is int]
        return sum(last) // len(last) if last else None

    def context(self):
        return dict(
            company=self.company,
            mandate=self.answer("mandate"),
            counts=dict(self.counts),
            closed=self.months[-3:],
            next_profit=self.forecast(),
            unverified_notes=self.notes[-3:],
            pending=self.requests[-2:],
            cursor=len(self.events),
        )

    def tool(self, q):
        if type(q) != dict:
            raise ValueError("invalid brain query")
        op = q.get("op")
        if op == "history":
            kind = q.get("kind")
            if kind not in (
                "offer",
                "decision",
                "exception",
                "outcome",
                "close",
                "review",
            ):
                raise ValueError("history scope")
            rows = []
            for i in range(len(self.events) - 1, -1, -1):
                event, raw = self.events[i]
                if event != kind:
                    continue
                data = json.loads(raw)
                if "id" in q and data.get("id") != q["id"]:
                    continue
                rows.append(dict(source=i + 1, data=data))
                if len(rows) == 5:
                    break
            return rows
        if op == "knowledge":
            return self.answer(q["topic"])
        if op == "compare":
            # Sensitivity analysis, never privileged simulator reruns.
            base = self.forecast()
            if base is None:
                return {"status": "insufficient closed periods"}
            options = q["options"]
            if type(options) != list or not 2 <= len(options) <= 5:
                raise ValueError("alternatives")
            result = []
            for option in options:
                if set(option) != {"extra_revenue", "extra_cost"} or not all(
                    type(v) is int and abs(v) <= 10**9 for v in option.values()
                ):
                    raise ValueError("bounded assumptions")
                result.append(base + option["extra_revenue"] - option["extra_cost"])
            return dict(
                method="trailing profit plus assumed changes",
                baseline=base,
                scenarios=result,
            )
        if op in ("remember", "request_review"):
            text = q.get("text")
            if type(text) != str or not 0 < len(text.strip()) <= 400:
                raise ValueError("note")
            row = dict(
                text=text,
                source=len(self.events),
                status="pending human review"
                if op == "request_review"
                else "unverified",
            )
            if op == "remember":
                self.notes.append(row)
                self.publish("lesson", text)
            else:
                self.requests.append(row)
            self.observe(op, row)
            return dict(row, authorized=False)
        raise ValueError("unsupported brain operation")

    def summary(self):
        return dict(
            version=VERSION,
            head=self.head,
            events=len(self.events),
            company=self.company,
            counts=dict(self.counts),
            notes=list(self.notes),
            requests=list(self.requests),
            next_profit=self.forecast(),
            synthetic=True,
            external_effects=False,
        )

    def archive(self):
        return dict(
            summary=self.summary(), events=self.events, mandate=self.answer("mandate")
        )


@contextmanager
def capture():
    """Explicit, request-local evidence sink for deterministic product scenarios."""
    reports = []
    token = _sink.set(reports)
    try:
        yield reports
    finally:
        _sink.reset(token)


def current():
    brain = _active.get()
    if brain is None:
        raise RuntimeError("simulation scope required")
    return brain


def scenario(fn):
    """Isolate nested and concurrent runs while preserving existing response schemas."""

    @wraps(fn)
    def wrapped(*a, **kw):
        brain = Brain(fn.__module__ + "." + fn.__name__)
        token = _active.set(brain)
        try:
            brain.observe("start", {"mandate": brain.answer("mandate")})
            result = fn(*a, **kw)
            brain.observe(
                "finish",
                {
                    "status": "returned",
                    "fields": sorted(result) if type(result) == dict else [],
                },
            )
            if _sink.get() is not None:
                _sink.get().append(brain.summary())
            return result
        finally:
            _active.reset(token)

    return wrapped
