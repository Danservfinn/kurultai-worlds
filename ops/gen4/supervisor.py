"""Pure reference adapter. Has no model client. The caller owns pin checks, process isolation and metering."""

from app.generation4.schema import digest

from .protocol import unpack
from .trial import require


def deliberate(t, frame, infer):
    """infer accepts a visible frame and returns one typed proposal. Parallel samples are independent, serialized for equal resources."""
    require(
        t.loop in ("bare", "refine", "parallel"),
        "native loops must use their pinned implementation",
    )
    n = t.samples
    require(n <= frame["remaining_calls"], "insufficient calls")
    drafts = []
    for i in range(n):
        question = dict(frame)
        if t.loop == "refine" and drafts:
            question["previous"] = drafts[-1]
        answer = infer(question)
        if set(answer) != {"read"}:
            unpack(answer)
        drafts.append(answer)
    if t.loop == "parallel":
        # Modal complete action. Ties broken by the first sample, never by hidden profit.
        keys = [digest(x) for x in drafts]
        answer = drafts[max(range(n), key=lambda i: keys.count(keys[i]))]
    return answer, [digest(x) for x in drafts]


def validate_steps(candidate, frame, envelope, seen):
    """Steps must be logged by trusted supervisor, not by the model."""
    steps = envelope.get("steps", [])
    u = envelope["usage"]
    if not steps:
        return False
    require(len(steps) == u["calls"], "unmetered steps")
    for s in steps:
        require(
            s["receipt"] not in seen and s["receipt"] and s["frame"] == digest(frame),
            "unbound execution",
        )
        seen.add(s["receipt"])
        require(
            s["model"] == candidate.model
            and s["effort"] == candidate.effort
            and s["build"] == candidate.build,
            "route drift",
        )
        require(
            set(s["components"]) <= set(candidate.components), "disabled component ran"
        )
    for key in ("input_tokens", "output_tokens", "micros"):
        require(
            all(type(s[key]) is int and s[key] >= 0 for s in steps)
            and sum(s[key] for s in steps) == u[key],
            "meter mismatch",
        )
    t = candidate.treatment
    if t.loop in ("parallel", "refine", "bare"):
        require(len(steps) == t.samples, "sampling drift")
        outputs = [s["output"] for s in steps]
        for i, s in enumerate(steps):
            require(
                s.get("prior")
                == (outputs[i - 1] if i and t.loop == "refine" else None),
                "dependency drift",
            )
        chosen = (
            max(outputs, key=outputs.count) if t.loop == "parallel" else outputs[-1]
        )
        require(chosen == u["response"], "selection drift")
    return True
