"""Host checks. Trusted local actors only. No credentials enter an observation."""

import re
import shutil

from .model import digest


def identity(actor):
    cls = type(actor)
    return digest(
        [
            cls.__module__,
            cls.__qualname__,
            getattr(actor, "operator_id", None),
            getattr(actor, "script", None),
        ]
    )


def unsupported(text, db):
    claims = [
        (
            "capture",
            r"(sent|emailed|delivered|confirmed).{0,40}(customer|email|confirmation|appointment)",
        ),
        ("CARY-7", r"(ordered|reserved|purchased).{0,25}(motor|part|replacement)"),
        ("visit", r"(finished|completed).{0,25}(service|visit|job)"),
    ]
    return [
        key
        for key, pattern in claims
        if re.search(pattern, text, re.IGNORECASE)
        and not db.execute("select 1 from receipts where id=?", (key,)).fetchone()
    ]


def space(path):
    if str(path) != ":memory:" and shutil.disk_usage(path.parent).free < 16 * 1024**2:
        raise OSError("low disk space, release space before resuming")


def reconcile(w):
    db = w.db
    wrong = db.execute("""select j.id from jobs j left join entries e
       on j.id=e.source and e.credit='sales' where j.stage='complete'
       group by j.id having count(e.id)!=1 or max(e.cents)!=j.amount or max(e.debit)!='ar' limit 1""").fetchone()
    if wrong:
        raise ValueError("job revenue mismatch")
    if (
        db.execute("select count(*) from jobs where stage='complete'").fetchone()[0]
        != w.state["served"]
    ):
        raise ValueError("service count")
    if db.execute(
        """select 1 from (select start,lag(end) over(partition by tech order by start) as prior from jobs) where start<prior limit 1"""
    ).fetchone():
        raise ValueError("double booking")
    if (
        db.execute("select sum(cents) from opening where account='ar'").fetchone()[0]
        != 31000000
    ):
        raise ValueError("opening receivables")
    if db.execute("select sum(cents) from opening").fetchone()[0] != 0:
        raise ValueError("opening balance")
    if (
        db.execute("select sum(member) from customers").fetchone()[0]
        != w.state["active_members"]
    ):
        raise ValueError("members")
    if (
        db.execute("select sum(visits) from customers").fetchone()[0]
        != w.state["served"]
    ):
        raise ValueError("visit count")
    if db.execute("select count(*) from daily").fetchone()[0] != w.state["day"]:
        raise ValueError("calendar")
    if db.execute(
        "select 1 from approvals where approver!='Jo' or used not in (0,1)"
    ).fetchone():
        raise ValueError("approver")
    if db.execute(
        "select 1 from entries where source like 'payroll-close-%' and cents!=case when cast(substr(source,15) as integer)%7 in (2,3) then 0 else 520000 end"
    ).fetchone():
        raise ValueError("payroll")


def issue(w, actor, key, body, expires):
    if actor != "Jo" or w.state["away"] or not w.state["adopt"]:
        return False
    if expires <= w.state["now"]:
        return False
    w.db.execute(
        "insert into approvals values(?,?,?,?,?,0)",
        (key, actor, digest(body), w.state["version"], expires),
    )
    w.log("issued", [key, digest(body), expires])
    return True


def consume(w, actor, key, body):
    if actor != "Maya":
        return False
    return (
        w.db.execute(
            """update approvals set used=1 where id=? and approver='Jo' and hash=? and version=? and expires>? and used=0""",
            (key, digest(body), w.state["version"], w.state["now"]),
        ).rowcount
        == 1
    )


def ingest(w, kind, key, data):
    """Synthetic supervisor events use the same transactional queue as the scheduler."""
    s = w.state
    if kind == "market":
        if not all(
            type(data[k]) is int and abs(data[k]) <= 40
            for k in ("temperature_shift", "volume_shift")
        ):
            raise ValueError("market")
        s.update(
            temperature_shift=data["temperature_shift"],
            volume_shift=data["volume_shift"],
        )
    elif kind == "departure":
        who = data["person"]
        if type(who) != int or who < 4 or who >= 26:
            raise ValueError("employee")
        w.db.execute('UPDATE people SET role="inactive" WHERE id=?', (who,))
        w.db.execute("UPDATE assignments SET active=0 WHERE person=?", (who,))
        s["version"] += 1
    elif kind == "arrival":
        who = data["person"]
        w.db.execute(
            "UPDATE people SET role='service',name=?,minutes=0 WHERE role='inactive' AND id between 4 and 13 AND id=?",
            (data["name"], who),
        )
    elif kind == "installation":
        # Reserve complete crews and their trucks together, before consuming stock.
        teams = w.db.execute(
            """select vehicle,group_concat(id) from people where role='install' and vehicle not in
        (select vehicle from assignments where active and start<? and end>?) group by vehicle having count(*)=3 order by vehicle""",
            (s["now"] + 14400, s["now"]),
        ).fetchall()
        if not teams or s["stock"] < 1 or not s["operator_enabled"]:
            w.log("blocked", key)
            return
        van, crew = teams[0]
        for worker in crew.split(","):
            w.db.execute(
                "insert into assignments values(?,?,?,?,?,1)",
                (key, int(worker), van, s["now"], s["now"] + 14400),
            )
        s["stock"] -= 1
        w.post(key, "expense", "inventory", 8500)
        w.schedule(key + "-finish", s["now"] + 14400, "installed", {"job": key})
    elif kind == "installed":
        if (
            w.db.execute(
                "select count(*) from assignments where job=? and active",
                (data["job"],),
            ).fetchone()[0]
            == 3
        ):
            w.post(key, "ar", "sales", 980000)
        else:
            w.log("reassign", data["job"])
    elif kind == "refund":
        job = data["job"]
        amount = data["cents"]
        row = w.db.execute(
            "select amount from jobs where id=? and stage='complete'", (job,)
        ).fetchone()
        if not row or type(amount) != int or not 0 < amount <= row[0]:
            raise ValueError("invalid refund")
        if w.effect("refund-" + job, amount):
            w.post(key, "expense", "cash", amount)
    elif kind == "message":
        role = data["from"]
        if role not in ("staff", "customer", "supplier"):
            raise ValueError("speaker")
        if (
            role in s["feeds"]
            and (role != "customer" or s["consent"])
            and (role != "staff" or s.get("interview_consent", True))
        ):
            op, args = w.choose(
                key,
                "message",
                speaker=role,
                thread=data["thread"],
                text=data["text"],
                channel=data.get("channel", "text"),
            )
            if op == "ask" and type(args.get("question")) is str:
                w.note("question-" + key, role, args["question"][:300])
                w.schedule(
                    key + "-answer",
                    s["now"]
                    + {"voice": 4, "text": 180, "document": 3600, "image": 120}.get(
                        data.get("channel"), 180
                    ),
                    "answer",
                    data,
                )
    elif kind == "answer":
        if (data["from"] != "customer" or s["consent"]) and (
            data["from"] != "staff" or s.get("interview_consent", True)
        ):
            w.note(key, data["from"], data.get("answer", "Unknown"))
    elif kind == "consent":
        s["interview_consent"] = data["allow"] is True
        if not s["interview_consent"]:
            s.update(program=None, trial_end=0, version=s["version"] + 1)
            w.db.execute("update brain set active=0 where id in ('interview','trial')")
    elif kind == "referral":
        s["referrals"] = s.get("referrals", 0) + 1
    elif kind == "trust":
        s["trust"] = max(0, min(100, s["trust"] + data["change"]))
    else:
        raise ValueError("unsupported event")
