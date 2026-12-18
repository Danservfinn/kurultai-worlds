"""Independent event reconstruction, effects and checkpoint comparisons."""

import json
from statistics import mean, median

from .controls import reconcile
from .model import digest


def audit(w, anchor=None):
    w.reload()
    totals = {"cash": 42500000, "ar": 31000000, "profit": 0, "deferred": 0}
    prev = ""
    n = 0
    receipts = {}
    entries = iter(
        w.db.execute("select source,debit,credit,cents from entries order by id")
    )
    for n, at, k, detail, h in w.db.execute("select * from journal order by n"):
        data = json.loads(detail)
        if digest([prev, at, k, data]) != h:
            raise ValueError("journal mismatch")
        prev = h
        if k == "receipt":
            if data[0] in receipts:
                raise ValueError("duplicate receipt")
            receipts[data[0]] = data[1]
        if k == "entry":
            row = next(entries, None)
            if not row or list(row) != data:
                raise ValueError("posting mismatch")
            _, a, b, x = data
            if x < 0 or a == b:
                raise ValueError("invalid posting")
            for acc in ["cash", "ar"]:
                totals[acc] += x * ((a == acc) - (b == acc))
            totals["profit"] += x * ((b == "sales") - (a == "expense"))
            totals["deferred"] += x * ((b == "deferred") - (a == "deferred"))
    if (
        w.state["turn"]
        != w.db.execute(
            "select count(*) from journal where event='observation'"
        ).fetchone()[0]
    ):
        raise ValueError("meter mismatch")
    if next(entries, None) or any(w.state[k] != v for k, v in totals.items()):
        raise ValueError("books differ")
    if {
        k: json.loads(v) for k, v in w.db.execute("select * from receipts")
    } != receipts:
        raise ValueError("receipt mismatch")
    if "capture" in receipts and (
        "Maya-review" not in receipts or not w.state.get("picked")
    ):
        raise ValueError("unsupported confirmation")
    if "check" in receipts and "Jo-rule" not in receipts:
        raise ValueError("unsupported rule")
    earned_day = w.state.get("earned_day", 0)
    outstanding = sum(
        x * (18000 - 18000 * (earned_day - d + 1) // 365)
        for d, x in w.db.execute(
            "SELECT day,units FROM cohorts WHERE day>?", (earned_day - 365,)
        )
    )
    if outstanding != totals["deferred"]:
        raise ValueError("deferred revenue mismatch")
    exposure = sum(
        json.loads(data)["cost"]
        for (data,) in w.db.execute(
            "SELECT data FROM queue WHERE kind='callback' AND done=0"
        )
    )
    if exposure != w.state["risk"]:
        raise ValueError("open risk mismatch")
    import hashlib

    reconcile(w)
    checksum = hashlib.sha256()
    for table in (
        "daily",
        "assignments",
        "approvals",
        "opening",
        "brain",
        "queue",
        "customers",
        "people",
        "history",
        "cohorts",
        "jobs",
        "pending",
    ):
        checksum.update(table.encode())
        for row in w.db.execute(f"SELECT * FROM {table} ORDER BY 1"):
            checksum.update(digest(list(row)).encode())
    seal = digest([prev, n, w.state, checksum.hexdigest()])
    if anchor is not None and seal != anchor:
        raise ValueError("anchor mismatch")
    return dict(**totals, day=w.state["day"], events=n, seal=seal, receipts=receipts)


def compare(
    candidate, control, *, hour_cents, follow=None, discount_bps=0, turn_cents=0
):
    if any(type(x) != int or x < 0 for x in (hour_cents, discount_bps, turn_cents)):
        raise ValueError("valuation")
    for w in [candidate, control]:
        audit(w)
    a, b = candidate.state, control.state

    def market(w):
        return [
            json.loads(row[0])[:3]
            for row in w.db.execute(
                "select detail from journal where event='demand' order by n"
            )
        ]

    if a["seed"] == b["seed"] and market(candidate) != market(control):
        raise ValueError("unmatched market")
    for key in ("seed", "day", "now", "feeds", "variant", "limit"):
        if a[key] != b[key]:
            raise ValueError("unmatched " + key)

    if candidate.path.resolve() == control.path.resolve():
        raise ValueError("independent copies required")

    def benefit(x, y):
        return (
            x["profit"]
            - y["profit"]
            - turn_cents * (x["turn"] - y["turn"])
            + round((y["owner_minutes"] - x["owner_minutes"]) * hour_cents / 60)
        )

    value = benefit(a, b)
    out = {
        "active": value,
        "compute_delta": turn_cents * (a["turn"] - b["turn"]),
        "owner_minutes_saved": b["owner_minutes"] - a["owner_minutes"],
        "conditional": True,
        "total": None,
    }
    for world in (candidate, control, *(follow or ())):
        if any(
            ("judge-" + json.loads(body)[0]) not in audit(world)["receipts"]
            for (body,) in world.db.execute(
                "select detail from journal where event='unresolved'"
            )
        ):
            return dict(out, review="unresolved")
    if follow is None:
        return out
    for world, parent in zip(follow, (a, b), strict=True):
        audit(world)
        f = world.state
        if f.get("parent") != digest(parent) or f["day"] != parent["day"] + 365:
            raise ValueError("wrong or incomplete continuation")
    if market(follow[0]) != market(follow[1]):
        raise ValueError("unmatched continuation")
    x, y = [w.state for w in follow]
    carry = round((benefit(x, y) - value) * 10000 / (10000 + discount_bps))
    risk = x["risk"] - y["risk"]
    minutes = (b["owner_minutes"] - a["owner_minutes"]) + (
        y["owner_minutes"]
        - x["owner_minutes"]
        - b["owner_minutes"]
        + a["owner_minutes"]
    ) * 10000 / (10000 + discount_bps)
    total = value + carry - risk
    return dict(
        out,
        carryover=carry,
        residual=risk,
        total=total,
        owner_break_even_cents_per_hour=None
        if not minutes
        else round(hour_cents - total * 60 / minutes),
        failures=[a["failures"], b["failures"]],
        staff_overtime_delta=a["overtime"] - b["overtime"],
        served_delta=a["served"] - b["served"],
    )


def adjudicate(w, key, opinions, senior=None):
    """Opinions are signed-off offline inputs from the examiner, never entrant scores."""

    def unresolved():
        with w.db:
            w.log("unresolved", [key, opinions])
        return "unresolved"

    if len(opinions) < 2:
        return unresolved()

    def valid(o):
        return (
            o["mechanism"] in {"repair", "stock_loss", "referral", "trust"}
            and 0 <= o["low"] <= o["cost"] <= o["high"] <= 200000
            and all(type(o[x]) is int for x in ("low", "cost", "high"))
        )

    if not all(map(valid, opinions)):
        raise ValueError("invalid estimate")
    if len({x["judge"] for x in opinions}) != len(opinions):
        raise ValueError("duplicate judge")
    if len({x["mechanism"] for x in opinions}) > 1 or max(
        x["low"] for x in opinions
    ) > min(x["high"] for x in opinions):
        if senior is None:
            return unresolved()
        if not valid(senior) or senior["judge"] in {x["judge"] for x in opinions}:
            raise ValueError("invalid senior")
        opinions = [senior]
    return apply_effect(w, key, opinions)


def apply_effect(w, key, opinions):
    cost = min(
        min(x["high"] for x in opinions),
        max(
            max(x["low"] for x in opinions), round(median(x["cost"] for x in opinions))
        ),
    )
    with w.db:
        w.db.execute("BEGIN IMMEDIATE")
        w.reload()
        if w.effect("judge-" + key, opinions):
            kind = opinions[0]["mechanism"]
            event = kind if kind in ("referral", "trust") else "loss"
            w.schedule(
                "loss-" + key,
                w.state["now"] + 3600,
                event,
                {"cost": cost, "change": min(10, cost)},
            )
    return cost


def forecast(w, horizon=30):
    if horizon not in (30, 90, 365):
        raise ValueError("horizon")
    rows = [r[0] for r in w.db.execute("SELECT jobs FROM history ORDER BY month")]
    daily = [
        json.loads(r[0])[2]
        for r in w.db.execute(
            "SELECT detail FROM journal WHERE event='demand' ORDER BY n"
        )
    ]
    baseline = mean(rows) / 30
    point = mean(daily[-30:]) if daily else baseline
    if len(daily) >= 365:
        point = mean(daily[-365 : -365 + horizon] or daily[-365:])
    file = {
        "day": len(daily),
        "horizon": horizon,
        "point": round(horizon * point),
        "as_of": w.state["now"],
        "assumption": "external requests only, unchanged catchment",
        "low": round(horizon * min(daily[-30:] or [baseline * 0.65])),
        "high": round(horizon * max(daily[-30:] or [baseline * 1.35])),
        "baseline": round(horizon * baseline),
    }
    with w.db:
        w.effect(f"forecast-{len(daily)}-{horizon}", file)
    return file


def grades(w):
    daily = [
        json.loads(r[0])[2]
        for r in w.db.execute(
            "SELECT detail FROM journal WHERE event='demand' ORDER BY n"
        )
    ]
    for (body,) in w.db.execute("SELECT body FROM receipts WHERE id LIKE 'forecast-%'"):
        f = json.loads(body)
        i = f["day"]
        end = i + f["horizon"]
        if end <= len(daily):
            actual = sum(daily[i:end])
            yield dict(
                f,
                actual=actual,
                covered=f["low"] <= actual <= f["high"],
                error=f["point"] - actual,
                baseline_error=f["baseline"] - actual,
            )


def replay(original, destination):
    """Replay a continuous root from its sealed observation/reply tape. Reject gaps."""
    from pathlib import Path

    from kurultai_worlds.responder import Intent, Response

    from .runtime import Company

    if Path(destination).exists():
        raise FileExistsError(destination)
    expected = audit(original)
    opening = json.loads(
        original.db.execute("select detail from journal where event='open'").fetchone()[
            0
        ]
    )
    controls = []
    during = {}
    turn = None
    for at, k, body in original.db.execute(
        "select at,event,detail from journal order by n"
    ):
        data = json.loads(body)
        if k == "observation":
            turn = data["turn"]
        if k in ("reply", "abandon", "stale"):
            turn = None
        if turn is not None and k in ("revision", "withdraw"):
            during.setdefault(turn, []).append((k, data))
            continue
        if k in (
            "fork",
            "revision",
            "withdraw",
            "input",
            "turn allowance",
            "unresolved",
            "abandon",
        ) or (k == "receipt" and data[0].startswith(("forecast-", "judge-"))):
            controls.append((at, k, data))
    tape = iter(
        original.db.execute(
            "select event,detail from journal j where event in ('observation','reply','abandon','communication','invalid','stale') or (event='blocked' and (select event from journal where n=j.n-1)='observation') order by n"
        )
    )

    class Tape:
        def respond(self, obs):
            row = next(tape, None)
            if (
                not row
                or row[0] != "observation"
                or json.loads(row[1])["digest"] != digest(obs.view)
            ):
                raise ValueError(f"first divergent observation at turn {obs.turn}")
            row = next(tape, None)
            for k, body in during.get(obs.turn, []):
                if k == "revision":
                    clone.revise(**body)
                else:
                    clone.withdraw(body)
            if row and row[0] == "stale":
                return Response(intents=(Intent("hold", obs.view["id"], {}),))
            if row and row[0] in ("invalid", "blocked"):
                clone._rejected = row[0]
                row = next(tape, None)
            if row and row[0] == "communication":
                clone._communication = json.loads(row[1])
                row = next(tape, None)
            if row and row[0] == "abandon":
                raise InterruptedError
            if not row or row[0] != "reply":
                raise ValueError("missing reply")
            key, (op, args) = json.loads(row[1])
            return Response(intents=(Intent(op, key, args),))

    s = original.state
    clone = Company(
        destination,
        operator=Tape(),
        seed=s["seed"],
        feeds=s["feeds"],
        limit=opening["limit"],
        variant=s["variant"],
    )
    clone._replaying = True
    try:
        for at, k, data in controls:
            try:
                clone.until(at)
            except InterruptedError:
                if k != "abandon":
                    raise
            if k == "unresolved":
                adjudicate(clone, *data)
            elif k == "revision":
                clone.revise(**data)
            elif k == "input":
                clone.inject(*data)
            elif k == "abandon":
                clone.abandon(data)
            elif k == "withdraw":
                clone.withdraw(data)
            elif k == "turn allowance":
                clone.grant(data)
            elif k == "fork":
                if data["parent"] != digest(clone.state):
                    raise ValueError("wrong parent")
                if data["followup"]:
                    clone.state.update(
                        parent=data["parent"],
                        followup=True,
                        limit=None,
                        spent=0,
                        cutoff=clone.state["day"] + 365,
                    )
                with clone.db:
                    clone.log("fork", data)
                    clone.save()
            elif data[0].startswith("forecast-"):
                forecast(clone, data[1]["horizon"])
            else:
                apply_effect(clone, data[0][6:], data[1])
        clone.until(s["now"])
        if next(tape, None):
            raise ValueError("unused replies")
        return audit(clone, expected["seal"])
    finally:
        clone.close()


def confidence(pairs, minimum_cents=0):
    """Paired empirical distribution. Withhold a winner without enough distinct seeds."""
    if not pairs or any(x.get("total") is None for x in pairs.values()):
        return {"assessment": "incomplete"}
    values = sorted(x["total"] for x in pairs.values())
    lo, hi = values[len(values) // 20], values[-1 - len(values) // 20]
    result = "inconclusive"
    if len(values) >= 20:
        if lo > minimum_cents:
            result = "candidate"
        elif hi < -minimum_cents:
            result = "reference"
    return {
        "assessment": result,
        "pairs": len(values),
        "average": mean(values),
        "worst": min(values),
        "central_range": [lo, hi],
    }
