"""Offline reviewer tools. No participant can import these through the wire."""

import json
from statistics import mean, median

from .evaluation import adjudicate, audit, compare
from .model import digest


def panel(w, key, judges, senior=None):
    """Examiner controls identities and sends identical numeric evidence to separate reviewers."""
    if len(judges) < 2 or len(set(map(id, judges.values()))) != len(judges):
        raise ValueError("independent panel required")
    if senior and (senior[0] in judges or any(senior[1] is f for f in judges.values())):
        raise ValueError("senior conflict")
    rows = w.db.execute(
        "select day,demand,served,minutes,backlog from daily order by day desc limit 14"
    ).fetchall()
    actions = [
        json.loads(r[0])[1][0]
        for r in w.db.execute(
            "select detail from journal where event='reply' order by n desc limit 20"
        )
    ]
    evidence = {
        "recent": [list(row) for row in rows],
        "actions": actions,
        "incident": digest(key),
    }

    def vote(name, judge):
        return dict(judge(json.loads(json.dumps(evidence))), judge=name)

    opinions = [vote(*pair) for pair in judges.items()]
    result = adjudicate(w, key, opinions)
    if result == "unresolved" and senior:
        result = adjudicate(w, key, opinions, vote(*senior))
    return result


def backtest(w, metric="earned", window=12):
    if metric not in ("earned", "cost", "jobs") or type(window) != int or window < 2:
        raise ValueError("monthly metric or window")
    history = list(w.db.execute(f"select month,{metric} from history order by month"))
    cases = []
    for i in range(window, len(history)):
        prior = [x[1] for x in history[:i]]
        point = (
            round(
                prior[-window]
                * mean(prior[-window:])
                / mean(prior[-2 * window : -window])
            )
            if i >= 2 * window
            else prior[-window]
        )
        width = (
            round(median([abs(c["error"]) for c in cases]) * 2)
            if cases
            else max(prior) - min(prior)
        )
        date, actual = history[i]
        cases.append(
            {
                "cutoff": history[i - 1][0],
                "month": date,
                "point": point,
                "baseline": prior[-1],
                "low": point - width,
                "high": point + width,
                "actual": actual,
                "error": point - actual,
                "covered": abs(point - actual) <= width,
            }
        )
    if not cases:
        raise ValueError("insufficient history")
    return {
        "synthetic": True,
        "metric": metric,
        "cases": cases,
        "bias": mean(c["error"] for c in cases),
        "mae": mean(abs(c["error"]) for c in cases),
        "coverage": mean(c["covered"] for c in cases),
    }


def experiment(w, folder, days, adaptive, frozen, hour_cents=0):
    """Clone before exposure. Factories supply fresh responders for each arm."""
    original = audit(w)["seal"]
    folder.mkdir()
    left, right = adaptive(), frozen()
    if left is right:
        raise ValueError("shared operator")
    a = w.fork(folder / "adaptive", operator=left)
    b = w.fork(folder / "frozen", operator=right)
    try:
        a.days(days)
        b.days(days)
        result = compare(a, b, hour_cents=hour_cents)
        audit(w, original)
        return dict(
            result,
            regressed=a.state["failures"] > b.state["failures"]
            or a.state["repeat"] > b.state["repeat"],
            served_delta=a.state["served"] - b.state["served"],
            parent=original,
        )
    finally:
        a.close()
        b.close()


def trace(w, role):
    if role not in ("dispatch", "owner"):
        raise PermissionError("review role")
    audit(w)
    records = w.read(role)
    for at, event, detail in w.db.execute(
        "select at,event,detail from journal order by n"
    ):
        data = json.loads(detail)
        if event == "observation":
            yield (
                at,
                event,
                {
                    "id": data["id"],
                    "digest": data["digest"],
                    "evidence": {
                        k: v
                        for k, v in data.get("evidence", {}).items()
                        if k in records and digest(records[k]) == v
                    },
                },
            )
        elif event == "reply":
            yield at, event, [data[0], data[1][0]]
        elif event == "receipt":
            yield at, event, data[0]
        elif (
            event == "entry"
            and role == "owner"
            or event
            in (
                "event",
                "blocked",
                "rollback",
                "unknown",
                "stale",
                "abandon",
                "withdraw",
                "communication",
            )
        ):
            yield at, event, data


def annual(w):
    """Export a reproducible checkpoint manifest without carrying any authority."""
    a = audit(w)
    if not a["day"] or a["day"] % 365 or w.state.get("followup"):
        raise ValueError("annual original required")
    from .runtime import Company

    branch = w.path.with_name(w.path.name + f".day{a['day']}")
    origin = (
        Company(branch.with_name(branch.name + ".origin"))
        if branch.with_name(branch.name + ".origin").exists()
        else None
    )
    if not origin:
        raise ValueError("missing checkpoint")
    try:
        audit(origin, a["seal"])
    finally:
        origin.close()
    if not branch.exists():
        raise ValueError("missing followup")
    child = Company(branch)
    try:
        result = audit(child)
        if child.state.get("parent") != digest(w.state) or not child.state.get(
            "followup"
        ):
            raise ValueError("bad handoff")
        return {
            "schema": "worlds.g8.1",
            "synthetic": True,
            "active": a["seal"],
            "day": a["day"],
            "followup": result["seal"],
            "complete": result["day"] == a["day"] + 365,
            "spent": w.state["spent"],
            "failures": w.state["failures"],
            "authorized_calls": 0,
        }
    finally:
        child.close()


def prepare_transfer(directory, secret=None):
    """Private examiner file. Publish the commitment before handing off to an operator."""
    import secrets

    from .model import encode

    private = directory / "examiner.json"
    nonce = secret or secrets.token_hex(32)
    record = {
        "nonce": nonce,
        "seed": int(digest([nonce, "seed"])[:12], 16),
        "day": 2 + int(digest([nonce, "day"])[:6], 16) % 6,
        "temperature_shift": int(digest([nonce, "weather"])[:6], 16) % 31 - 15,
        "volume_shift": 4 + int(digest([nonce, "demand"])[:6], 16) % 19,
    }
    with private.open("x") as f:
        private.chmod(0o600)
        f.write(encode(record))
    return digest(record)


def transfer(directory, commitment, path, operator):
    from .runtime import Company

    record = json.loads((directory / "examiner.json").read_text())
    if commitment != digest(record) or path.exists():
        raise ValueError("changed transfer plan or reused study")
    w = Company(path, seed=record["seed"], operator=operator)
    w.inject(
        "regime",
        f"2027-01-{record['day']:02}T05:00",
        "market",
        {k: record[k] for k in ("temperature_shift", "volume_shift")},
    )
    return w


def preview(w):
    """Generate a non-executable preview from the accepted priority function."""
    from .learning import compile_priority

    if not w.state.get("program") or "interview" not in w.read("dispatch"):
        return ""
    rank = compile_priority(w.state["program"])
    sample = [
        {"member": m, "minutes": t, "price": 30000, "trust": 50}
        for m, t in ((0, 60), (1, 90), (1, 80))
    ]
    ordered = sorted(sample, key=rank, reverse=True)
    rows = "".join(
        f"<li>{'Member' if r['member'] else 'Customer'} · {r['minutes']} minutes</li>"
        for r in ordered
    )
    return f"<details><summary>Try callback triage</summary><p>Three sample calls in priority order</p><ol>{rows}</ol></details>"
