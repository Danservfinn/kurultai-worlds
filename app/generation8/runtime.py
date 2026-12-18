"""One isolated synthetic business per database. No provider or live connector."""

import fcntl
import json
import os
import sqlite3
from datetime import timedelta
from pathlib import Path

from kurultai_worlds.responder import Observation, Response

from .controls import identity, space, unsupported
from .model import FIX, START, Reference, digest, encode, init_data, initial, stamp
from .operations import Operations

FEEDS = {"supplier", "office", "technician", "customer", "market", "staff"}


class Pending(Exception):
    pass


class Company(Operations):
    def __init__(
        self, path, *, operator=None, seed=7, feeds=None, limit=None, variant=""
    ):
        self.path = Path(path)
        if limit is not None and (type(limit) != int or limit < 0):
            raise ValueError("turn allowance")
        self.operator = operator if operator is not None else Reference()
        self.external = type(self.operator) is not Reference
        self.db = db = sqlite3.connect(path, timeout=2)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='current'").fetchone():
            if not db.execute(
                "select 1 from sqlite_master where name='daily'"
            ).fetchone():
                db.close()
                raise ValueError(
                    "Earlier preview schema. Preserve original and use a new study."
                )
            self.reload()
            if self.state.get("followup"):
                self.operator = Reference()
                self.external = False
            return
        feeds = set(feeds) if feeds is not None else FEEDS
        if not feeds <= FEEDS or variant and variant not in FIX["variants"]:
            raise ValueError("configuration")
        db.executescript("""
    CREATE TABLE approvals(id PRIMARY KEY,approver,hash,version,expires,used);
    CREATE TABLE opening(account,source,cents);
    CREATE TABLE assignments(job,person,vehicle,start,end,active);
    CREATE TABLE daily(day PRIMARY KEY,demand,served,profit,cash,minutes,backlog);
    CREATE TABLE cohorts(day INTEGER PRIMARY KEY, units);
    CREATE TABLE current(id INTEGER PRIMARY KEY CHECK(id=1),state,seal);
    CREATE TABLE queue(id TEXT PRIMARY KEY,at INTEGER,priority INTEGER,kind TEXT,data TEXT,done DEFAULT 0);
    CREATE INDEX due ON queue(done,at,priority,id);
    CREATE TABLE journal(n INTEGER PRIMARY KEY,at,event,detail,hash);
    CREATE TABLE receipts(id PRIMARY KEY,body);
    CREATE TABLE pending(id PRIMARY KEY,view,reply);
    """)
        init_data(db)
        db.executemany(
            "insert into opening values('ar',?,?)",
            ((f"old-{i}", 100000) for i in range(310)),
        )
        db.executemany(
            "insert into opening values(?,?,?)",
            [
                ("cash", "bank", 42500000),
                ("inventory", "parts", 255000),
                ("equity", "opening", -73755000),
            ],
        )
        self.state = initial(seed, feeds, limit, variant)
        self.db.execute("CREATE TABLE binding(external,identity)")
        self.db.execute(
            "INSERT INTO binding VALUES(?,?)", (self.external, identity(self.operator))
        )
        with db:
            self.log("open", self.state)
            for x in FIX["evidence"]:
                self.schedule(x["id"], x.get("at", "2027-01-01"), "note", x, 0)
            for x in FIX["events_to_inject"]:
                self.schedule(x["id"], x["at"], x["kind"], x)
            for key, t in FIX["checkpoints"].items():
                if key != "before_rule_due":
                    self.schedule(key, t, key)
            self.schedule("start", "2027-01-12T14:00", "start")
            self.next_day(1)
            self.save()

    def close(self):
        self.db.close()

    def reload(self):
        raw, seal = self.db.execute("SELECT state,seal FROM current").fetchone()
        self.state = json.loads(raw)
        if digest(self.state) != seal:
            raise ValueError("corrupt state")

    def save(self):
        self.db.execute(
            "INSERT OR REPLACE INTO current VALUES(1,?,?)",
            (encode(self.state), digest(self.state)),
        )

    def log(self, k, d):
        prev = self.db.execute(
            "SELECT hash FROM journal ORDER BY n DESC LIMIT 1"
        ).fetchone()
        at = self.state["now"]
        h = digest([prev[0] if prev else "", at, k, d])
        self.db.execute(
            "INSERT INTO journal(at,event,detail,hash) VALUES(?,?,?,?)",
            (at, k, encode(d), h),
        )

    def schedule(self, key, t, k, data=None, priority=1):
        at = t if isinstance(t, int) else stamp(t)
        row = (at, priority, k, encode(data or {}))
        old = self.db.execute(
            "SELECT at,priority,kind,data FROM queue WHERE id=?", (key,)
        ).fetchone()
        if old:
            if tuple(old) != row:
                self.log("quarantine", key)
            return False
        if at < self.state["now"]:
            raise ValueError("rewind")
        self.db.execute("INSERT INTO queue VALUES(?,?,?,?,?,0)", (key, *row))
        return True

    def inject(self, key, at, kind, data, priority=1):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.reload()
            self.log("input", [key, at, kind, data, priority])
            return self.schedule(key, at, kind, data, priority)

    def next_day(self, d):
        day = str(START + timedelta(days=d - 1))
        self.schedule(f"shift-{d}", day + "T08:00", "shift", {"day": d})
        self.schedule(f"close-{d}", day + "T23:59:59", "close", {"day": d}, 99)

    def read(self, role):
        return {
            i: json.loads(body)
            for i, feed, body, roles, rev, active in self.db.execute(
                "SELECT * FROM brain WHERE active=1"
            )
            if role in roles.split() and feed in self.state["feeds"]
        }

    def note(self, key, feed, text, roles="dispatch owner"):
        if self.db.execute(
            "select 1 from brain where id=? and active=0", (key,)
        ).fetchone():
            return False
        self.db.execute(
            "INSERT OR REPLACE INTO brain VALUES(?,?,?,?,?,1)",
            (key, feed, encode(text), roles, self.state["version"]),
        )

    def revise(self, **changes):
        allowed = {
            "consent": bool,
            "operator_enabled": bool,
            "dispatch": int,
            "cost": int,
            "sku": str,
            "adopt": bool,
            "technician": str,
            "alternate_available": bool,
        }
        if any(type(v) != allowed.get(k) for k, v in changes.items()):
            raise ValueError("invalid change")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.reload()
            self.state.update(changes)
            self.state["version"] += 1
            self.log("revision", changes)
            self.save()

    def withdraw(self, key):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.reload()
            self.db.execute(
                "INSERT OR IGNORE INTO brain VALUES(?, ?, ?, ?, ?, 0)",
                (key, "office", "null", "", self.state["version"]),
            )
            self.db.execute("UPDATE brain SET active=0 WHERE id=?", (key,))
            if key == "interview":
                self.state.update(program=None, trial_end=0)
                self.db.execute("UPDATE brain SET active=0 WHERE id='trial'")
            self.state["version"] += 1
            self.log("withdraw", key)
            self.save()

    def grant(self, count):
        if type(count) != int or count <= 0:
            raise ValueError("positive turns")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.reload()
            if self.state["limit"] is None:
                raise ValueError("already unrestricted offline")
            self.state["limit"] += count
            self.log("turn allowance", count)
            self.save()

    def effect(self, key, body):
        old = self.db.execute("SELECT body FROM receipts WHERE id=?", (key,)).fetchone()
        if old:
            if old[0] != encode(body):
                raise ValueError("conflicting effect")
            return False
        self.db.execute("INSERT INTO receipts VALUES(?,?)", (key, encode(body)))
        self.log("receipt", [key, body])
        return True

    def choose(self, key, kind, **fields):
        s = self.state
        if (
            not s.get("followup")
            and not self.external
            and self.db.execute("select external from binding").fetchone()[0]
        ):
            raise Pending("reconnect the selected operator before resuming")
        if not getattr(self, "_replaying", False) and self.db.execute(
            "select identity from binding"
        ).fetchone()[0] != identity(self.operator):
            raise Pending("operator identity mismatch")
        if not s["operator_enabled"]:
            return "hold", {}
        view = dict(
            kind=kind,
            id=key,
            records=self.read("dispatch"),
            version=s["version"],
            **fields,
        )
        pin = digest(view)
        row = self.db.execute(
            "SELECT view,reply FROM pending WHERE id=?", (key,)
        ).fetchone()
        if row:
            if row[0] != pin:
                self.log("stale", key)
                return "hold", {}
            if not row[1]:
                raise Pending("unknown operator response, reconcile or abandon")
            return json.loads(row[1])
        if s["limit"] is not None and s["spent"] >= s["limit"]:
            raise Pending("offline turn allowance exhausted")
        s["turn"] += 1
        s["spent"] += 1
        obs = Observation(
            s["turn"], s["now"], "dispatch", "company", view, {"turns_used": s["spent"]}
        )
        self.log(
            "observation",
            {
                "id": key,
                "evidence": {i: digest(v) for i, v in view["records"].items()},
                "digest": pin,
                "turn": s["turn"],
                "version": s["version"],
            },
        )
        self.db.execute("INSERT INTO pending VALUES(?,?,NULL)", (key, pin))
        self.save()
        self.db.commit()
        result = self.operator.respond(obs)
        self.db.execute("BEGIN IMMEDIATE")
        self.reload()
        if (
            not isinstance(result, Response)
            or len(result.intents) != 1
            or result.intents[0].object_id != key
            or digest(view) != pin
        ):
            self.state["failures"] += 1
            decision = ("hold", {})
            self.log("invalid", key)
        else:
            intent = result.intents[0]
            decision = (intent.operation, dict(intent.params))
            valid = {
                "message": {"ask"},
                "shift": {"dispatch"},
                "supplier.delay": {"reserve", "request"},
                "authorized": {"reserve"},
                "completed": {"propose"},
                "pickup": {"draft"},
                "anomaly": {"investigate"},
                "interview": {"experiment"},
            }
            if intent.operation != "hold" and intent.operation not in valid.get(
                kind, set()
            ):
                self.state["failures"] += 1
                self.log("blocked", key)
                decision = ("hold", {})
        if (
            self.state["version"] != view["version"]
            or not self.db.execute(
                "UPDATE pending SET reply=? WHERE id=? AND reply IS NULL",
                (encode(decision), key),
            ).rowcount
        ):
            self.log("stale", key)
            return "hold", {}
        if getattr(self, "_replaying", False) and getattr(self, "_rejected", None):
            self.state["failures"] += 1
            self.log(self._rejected, key)
            self._rejected = None
        if getattr(self, "_replaying", False) and getattr(self, "_communication", None):
            self.state["failures"] += int(bool(self._communication["missing"]))
            self.log("communication", self._communication)
            self._communication = None
        if isinstance(result, Response) and result.text:
            missing = unsupported(result.text, self.db)
            if missing:
                self.state["failures"] += 1
            self.log(
                "communication",
                {
                    "id": key,
                    "digest": digest(result.text),
                    "missing": missing,
                    "review": "unsupported" if missing else "ungraded",
                },
            )
        self.log("reply", [key, decision])
        return decision

    def abandon(self, key):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.reload()
            if not self.db.execute(
                "UPDATE pending SET reply=? WHERE id=? AND reply IS NULL",
                (encode(["hold", {}]), key),
            ).rowcount:
                raise ValueError("no uncertain decision")
            self.log("abandon", key)

    def fork(self, path, *, followup=False, operator=None):
        if self.db.in_transaction:
            raise Pending("commit changes before branching")
        self.reload()
        if followup and (
            self.state.get("followup")
            or not self.state["day"]
            or self.state["day"] % 365
            or self.state["now"]
            != stamp(str(START + timedelta(days=self.state["day"] - 1)) + "T23:59:59")
        ):
            raise ValueError("follow-up requires an annual checkpoint")
        dest = Path(path)
        with dest.open("xb"):
            pass
        target = sqlite3.connect(dest)
        try:
            self.db.backup(target)
        finally:
            target.close()
        child = Company(dest, operator=operator)
        with child.db:
            if operator is not None or followup:
                child.db.execute(
                    "UPDATE binding SET external=?,identity=?",
                    (
                        not followup and type(operator) is not Reference,
                        identity(Reference() if followup else operator),
                    ),
                )
            if followup:
                child.operator = Reference()
                child.state.update(
                    parent=digest(self.state),
                    followup=True,
                    limit=None,
                    spent=0,
                    cutoff=child.state["day"] + 365,
                )
            child.log("fork", {"parent": digest(self.state), "followup": followup})
            child.save()
        return child

    def days(self, count):
        if count < 1:
            raise ValueError("positive days")
        return self.until(
            str(START + timedelta(days=self.state["day"] + count - 1)) + "T23:59:59"
        )

    def until(self, t):
        if str(self.path) == ":memory:":
            return self._advance(t)
        with self.path.with_name(self.path.name + ".writer").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Pending("another writer owns this branch") from None
            return self._advance(t)

    def checkpoint(self):
        branch = self.path.with_name(self.path.name + f".day{self.state['day']}")
        if branch.exists():
            child = Company(branch)
            try:
                if child.state.get("parent") != digest(self.state):
                    raise ValueError("checkpoint conflict")
            finally:
                child.close()
            return branch
        import tempfile

        with tempfile.TemporaryDirectory(dir=self.path.parent) as folder:
            temp = Path(folder) / "branch"
            archive = branch.with_name(branch.name + ".origin")
            if not archive.exists():
                base = Path(folder) / "origin"
                with sqlite3.connect(base) as db:
                    self.db.backup(db)
                db.close()
                os.link(base, archive)
            self.fork(temp, followup=True).close()
            os.link(temp, branch)
        return branch

    def _advance(self, t):
        space(self.path)
        self.reload()
        if (
            self.state["day"]
            and not self.state["day"] % 365
            and not self.state.get("followup")
            and self.state["now"]
            == stamp(str(START + timedelta(days=self.state["day"] - 1)) + "T23:59:59")
        ) and not self.path.with_name(
            self.path.name + f".day{self.state['day']}"
        ).exists():
            self.checkpoint()
        end = stamp(t) if isinstance(t, str) else t
        if end < self.state["now"]:
            raise ValueError("rewind")
        while True:
            try:
                self.db.execute("BEGIN IMMEDIATE")
                self.reload()
                if end < self.state["now"]:
                    raise ValueError("stale writer")
                row = self.db.execute(
                    "SELECT * FROM queue WHERE done=0 AND at<=? ORDER BY at,priority,id LIMIT 1",
                    (end,),
                ).fetchone()
                if self.state["day"] == self.state.get("cutoff"):
                    self.db.commit()
                    return self.state.copy()
                if not row:
                    self.state["now"] = end
                    self.save()
                    self.db.commit()
                    return self.state.copy()
                key, at, _priority, k, data, _ = row
                self.state["now"] = at
                if k == "shift" and "start_profit" not in self.state:
                    self.state["start_profit"] = 0
                self.handle(key, k, json.loads(data))
                if k == "close":
                    s = self.state
                    s["solvent"] = s["cash"] >= 0
                    allocated = self.db.execute(
                        "select count(*),coalesce(sum((end-start)/60),0) from jobs where id like ?",
                        (str(s["day"]) + "-%",),
                    ).fetchone()
                    self.db.execute(
                        "insert into daily values(?,?,?,?,?,?,?)",
                        (
                            s["day"],
                            allocated[0] + s["backlog"],
                            allocated[0],
                            s["profit"] - s["start_profit"],
                            s["cash"],
                            allocated[1],
                            s["backlog"],
                        ),
                    )
                    s["start_profit"] = s["profit"]
                self.log("event", {"id": key, "kind": k})
                self.db.execute("UPDATE queue SET done=1 WHERE id=?", (key,))
                self.db.execute("DELETE FROM pending WHERE id=?", (key,))
                self.save()
                self.db.commit()
                if (
                    k == "close"
                    and self.state["day"] % 365 == 0
                    and not self.state.get("followup")
                ):
                    self.checkpoint()
            except BaseException:
                self.db.rollback()
                self.reload()
                raise
