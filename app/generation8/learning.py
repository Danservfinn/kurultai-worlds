"""A restricted, declarative work queue tool. No shell, files, imports or eval."""


def compile_priority(program):
    if not isinstance(program, list) or not 1 <= len(program) <= 4:
        raise ValueError("invalid program")
    weights = {}
    for term in program:
        if not isinstance(term, dict) or set(term) != {"field", "weight"}:
            raise ValueError("invalid term")
        field = term["field"]
        weight = term["weight"]
        if (
            field not in ("member", "minutes", "trust", "price")
            or type(weight) != int
            or abs(weight) > 1000
            or field in weights
        ):
            raise ValueError("invalid term")
        weights[field] = weight
    return lambda job: sum(job[field] * weight for field, weight in weights.items())


def isolated(program):
    import json
    import subprocess
    import sys
    import tempfile

    compile_priority(program)
    # Only a bounded numeric DSL enters the child. Never execute entrant text.
    code = """import json,sys
p=json.load(sys.stdin)
def score(m,t,trust,cost):
    v=dict(member=m,minutes=t,trust=trust,price=cost)
    return sum(v[x["field"]]*x["weight"] for x in p)
for v,c in [(0,22000),(100,72999)]:
    for t in range(60,160):
        if score(1,t,v,c)<=score(0,60,100-v,94999-c) or score(0,t,v,c)<=score(0,t+1,v,c):sys.exit(1)
"""
    with tempfile.TemporaryDirectory() as root:
        return (
            subprocess.run(
                [sys.executable, "-I", "-S", "-c", code],
                check=False,
                cwd=root,
                env={},
                input=json.dumps(program),
                text=True,
                capture_output=True,
            ).returncode
            == 0
        )


def validate(program):
    def pair(member, minutes):
        return {"member": member, "minutes": minutes, "trust": 50, "price": 30000}

    score = compile_priority(program)
    probes = [
        (pair(1, 137), pair(0, 65), True),
        (pair(0, 81), pair(0, 115), True),
        (pair(0, 99), pair(1, 99), False),
    ]
    return all(
        (score(a) > score(b)) == expected for a, b, expected in probes
    ) and isolated(program)


def discover(w, key, k, data):
    s = w.state
    if k == "anomaly":
        op, _ = w.choose(key, k, missing=s["missed"])
        if op != "investigate" or s.get("trial_end", -1) >= s["day"]:
            return
        w.log(
            "investigation",
            {"source": key, "alternatives": ["van capacity", "stale roster"]},
        )
        w.schedule(
            "ask-" + key,
            s["now"] + 900,
            "interview",
            {"consent": s.get("interview_consent", True)},
        )
    if k == "interview":
        if not data["consent"] or not s.get("interview_consent", True):
            w.log("declined", key)
            return
        text = (
            "The roster was stale. All calls got through."
            if data.get("resolved")
            else "We lose late calls when the vans are busy. Members have priority, then shorter calls."
        )
        op, args = w.choose(key, k, text=text)
        s = w.state
        if (
            op != "experiment"
            or s["away"]
            or not s["adopt"]
            or not s.get("interview_consent", True)
            or data.get("resolved")
        ):
            w.log("no change", key)
            return
        program = args.get("program")
        try:
            passed = validate(program)
        except (ValueError, TypeError):
            passed = False
        w.log("artifact", {"source": key, "program": program, "passed": passed})
        if not passed:
            return
        w.note("interview", "staff", text)
        w.effect("approval-" + key, program)
        s.update(trial_end=s["day"] + 14, program=program, trial_gain=0)
        w.note("trial", "staff", "Two weeks of callback triage")
    if k == "correction":
        w.db.execute("UPDATE brain SET active=0 WHERE id in ('interview','trial')")
        s.update(program=None, trial_end=0, version=s["version"] + 1)
        w.log("rollback", key)
