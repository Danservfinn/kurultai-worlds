"""Pure research driver. The runner never imports an agent into the examiner or calls a provider."""

from __future__ import annotations

import json

from pydantic import ValidationError

from app.generation4.schema import SHOCKS, VERSION, Plan, Spec, digest

from .evaluator import outcomes
from .exam import Exam
from .protocol import CONTRACT, Candidate, Decision, Limits, Usage, unpack


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def packet(candidate, limits, exam, visible, history, remaining, nonce):
    c = (
        []
        if candidate.treatment.loop in ("bare", "parallel", "refine")
        else candidate.components
    )
    return {
        "contract": CONTRACT,
        "decision_schema": Decision.model_json_schema(),
        "nonce": nonce,
        "observation": visible,
        "evidence": history,
        "remaining": remaining,
        "features": c,
        "treatment": candidate.treatment.model_dump(),
        "remaining_reads": limits.reads - len(history),
        "remaining_calls": remaining["calls"],
        "instructions": [
            s
            for k, s in (
                (
                    "planning",
                    "Compare near and long-run outcomes for multiple actions.",
                ),
                (
                    "challenge",
                    "Check a competing explanation against independent evidence.",
                ),
                (
                    "verification",
                    "Verify effect receipts and reconcile mismatches before reporting success.",
                ),
            )
            if k in c
        ],
    }


def turn(exam, candidate, limits, port, trace, seen, session):
    obs = exam.open()
    remaining = {
        "calls": limits.calls,
        "tokens": limits.tokens,
        "micros": limits.cost_micros,
        "ms": limits.seconds * 1000,
    }
    history = []
    c = exam.count
    d = None
    for step in range(limits.calls):
        key = digest([session, exam.m, step])
        msg = packet(
            candidate, limits, exam, obs, history.copy(), remaining.copy(), key
        )
        raw = port(json.loads(json.dumps(msg)))
        turn_record = {"frame": msg, "envelope": raw}
        trace.append(turn_record)
        if raw.get("failure"):
            require(
                raw["failure"]
                in ("missing", "provider", "transport", "adapter", "timeout"),
                "unclassified failure",
            )
            c["adapter" if raw["failure"] == "adapter" else "infra"] += 1
            c["missing_usage"] += 1
            c["attempted_without_receipt"] += 1
            break
        u = Usage.model_validate(raw["usage"])
        require(
            u.request == digest(msg)
            and u.response == digest(raw["answer"])
            and u.configuration == digest(candidate.model_dump()),
            "receipt binding",
        )
        require(u.receipt not in seen, "duplicate receipt")
        seen.add(u.receipt)
        for field, value in {
            "calls": u.calls,
            "tokens": u.input_tokens + u.output_tokens,
            "micros": u.micros,
            "ms": u.ms,
        }.items():
            remaining[field] -= value
            c[field] += value
        if min(remaining.values()) < 0:
            c["budget"] += 1
            break
        t = candidate.treatment
        if t.input_rate is not None and t.output_rate is not None:
            estimate = u.input_tokens * t.input_rate + u.output_tokens * t.output_rate
            c["estimated_micros"] += estimate
            if u.micros == 0:
                remaining["micros"] -= estimate
                if remaining["micros"] < 0:
                    c["budget"] += 1
                    break
        action = raw["answer"]
        if (
            type(action) == dict
            and set(action) == {"read"}
            and type(action["read"]) == str
        ):
            if (
                len(history) >= limits.reads
                or remaining["calls"] < t.samples
                or remaining["tokens"] < 1
            ):
                c["budget"] += 1
                break
            name = action["read"]
            history.append({"source": name, "result": exam.read(name)})
            continue
        try:
            d, problems = unpack(action)
            if problems:
                turn_record["quarantined"] = problems
                c["quarantine"] += len(problems)
        except (ValidationError, ValueError):
            c["protocol"] += 1
        break
    # No fabricated success. Keep charges even if an operational action was held.
    if d is None:
        d = Decision(
            plan=Plan(ads=exam.world.spec.base_ads, segment=exam.world.focus),
            abstain="operational hold",
        )
        turn_record["hold"] = True
    cents = (limits.cost_micros - remaining["micros"] + 9999) // 10000
    return d, cents


def ledger(traces):
    prev = digest(VERSION)
    for item in traces:
        prev = digest([prev, item])
    return prev


def run_cell(config, port):
    """port takes only a visible JSON frame. In production it must terminate at an isolated metered supervisor."""
    spec = Spec.model_validate(config["spec"])
    candidate = Candidate.model_validate(config["candidate"])
    limits = Limits.model_validate(config["limits"])
    require(set(spec.stress) == set(SHOCKS), "all mandatory shocks required")
    session = digest(config)
    e = Exam(spec, candidate.components, config["variant"], candidate.treatment)
    trace = []
    receipts = set()
    for _ in range(spec.months):
        d, fee = turn(e, candidate, limits, port, trace, receipts, session)
        e.apply(d, fee)
    grade = outcomes(e)
    return {
        "cell": session,
        "transcript": trace,
        "chain": ledger(trace),
        "timeline": e.timeline,
        "grade": grade,
        "company_record": e.record.entries,
        "external_effects": e.broker.events,
    }


def verify(config, record):
    """No network, model, agent code or precomputed grades are trusted during replay."""
    require(
        record["cell"] == digest(config)
        and record["chain"] == ledger(record["transcript"]),
        "trial changed",
    )
    stream = iter(record["transcript"])

    def replay(msg):
        x = next(stream, None)
        require(
            x is not None and digest(msg) == digest(x["frame"]), "observation drift"
        )
        return x["envelope"]

    rebuilt = run_cell(config, replay)
    require(
        next(stream, None) is None and digest(record) == digest(rebuilt),
        "settlement drift",
    )
    return rebuilt["grade"]


def atif(candidate, record):
    steps = []
    for item in record["transcript"]:
        env = item["envelope"]
        steps.append(
            {
                "step_id": len(steps) + 1,
                "source": "user",
                "message": json.dumps(item["frame"], sort_keys=True),
            }
        )
        if "usage" in env:
            u = env["usage"]
            steps.append(
                {
                    "step_id": len(steps) + 1,
                    "source": "agent",
                    "message": json.dumps(env["answer"], sort_keys=True),
                    "metrics": {
                        "prompt_tokens": u["input_tokens"],
                        "completion_tokens": u["output_tokens"],
                        "cost_usd": u["micros"] / 1e6,
                    },
                    "extra": {
                        "receipt": u["receipt"],
                        "duration_ms": u["ms"],
                        "calls": u["calls"],
                    },
                }
            )
        else:
            steps.append(
                {
                    "step_id": len(steps) + 1,
                    "source": "system",
                    "message": env["failure"],
                }
            )
    return {
        "schema_version": "ATIF-v1.8",
        "session_id": record["cell"],
        "agent": {
            "name": candidate.name,
            "version": candidate.build,
            "model_name": candidate.model,
        },
        "steps": steps,
        "extra": {
            "chain": record["chain"],
            "scope": "examiner exchanges",
            "release": False,
        },
    }
