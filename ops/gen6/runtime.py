"""Fixture by default. Pilot campaigns supply a separate supervisor."""

import json
import os
import re
import select
import sqlite3
import subprocess
import time
import uuid

from app.generation4.schema import digest
from app.generation6.core import need, pack
from app.generation6.world import Choice
from ops.gen4.sandbox import argv

from .meter import Campaign


class Cell:
    def __init__(self, image):
        need(re.fullmatch("[a-f0-9]{64}", image), "pin image")
        self.name = "g6-" + uuid.uuid4().hex
        self.proc = subprocess.Popen(
            argv({"build": image}, {"memory_mb": 512, "cores": 1}, self.name),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0,
        )

    def exchange(self, packet):
        out = bytearray()
        data = memoryview((pack(packet) + "\n").encode())
        expiry = time.monotonic() + 10
        os.set_blocking(self.proc.stdin.fileno(), False)
        while True:
            timeout = expiry - time.monotonic()
            need(timeout > 0, "host watchdog")
            rd, wr, _ = select.select(
                [self.proc.stdout], [self.proc.stdin] if data else [], [], timeout
            )
            if wr:
                data = data[os.write(self.proc.stdin.fileno(), data) :]
            if rd:
                piece = os.read(self.proc.stdout.fileno(), 65536)
                need(piece and len(out) + len(piece) <= 65536, "bad response")
                out.extend(piece)
                if b"\n" in piece:
                    break
        need(not data and out.count(b"\n") == 1 and out.endswith(b"\n"), "framing")
        return json.loads(out)

    def close(self):
        self.proc.stdin.close()
        try:
            self.proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            subprocess.run(
                ["docker", "stop", "--time", "1", self.name],
                timeout=15,
                check=True,
                capture_output=True,
            )
            self.proc.wait(timeout=5)


class Bridge:
    def __init__(
        self,
        exchange,
        price="A",
        calls=60,
        tokens=200000,
        limit_micro=10000000,
        *,
        campaign=None,
        cell="fixture",
    ):
        need(
            price in ("A", "B")
            and all(type(x) is int and x >= 0 for x in (calls, tokens, limit_micro)),
            "budget",
        )
        self.exchange = exchange
        self.campaign = campaign or Campaign(
            calls=calls, tokens=tokens, micro=limit_micro
        )
        self.cell = cell
        self.pending = {}
        self.answers = {}
        self.left = calls
        self.tokens = tokens
        self.limit = limit_micro
        self.mult = 4 if price == "B" else 1
        self.usage = []
        self.micro = 0
        self.trace = []
        self.due = []
        self.db = sqlite3.connect(":memory:")
        self.db.execute(
            "create table events(n integer primary key, t int, kind text, body text)"
        )
        self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 131072)

    def read(self, query):
        need(
            type(query) == str
            and len(query) < 1024
            and query.lower().startswith("select "),
            "read only",
        )

        def allow(action, a, b, *args):
            safe = (
                action == sqlite3.SQLITE_SELECT
                or (action == sqlite3.SQLITE_READ and a == "events")
                or (
                    action == sqlite3.SQLITE_FUNCTION
                    and b in ("count", "sum", "min", "max", "json_extract")
                )
            )
            return sqlite3.SQLITE_OK if safe else sqlite3.SQLITE_DENY

        self.db.set_authorizer(allow)
        self.db.set_progress_handler(lambda: 1, 100000)
        try:
            result = self.db.execute(query).fetchmany(32)
            need(len(pack(result)) < 60000, "limit")
            return result
        finally:
            self.db.set_authorizer(None)
            self.db.set_progress_handler(None, 0)

    def turn(self, frame, kind="offer"):
        now = frame["time"]
        self.db.execute(
            "insert into events(t,kind,body) values(?,?,?)", (now, kind, pack(frame))
        )
        ack = digest([kind, frame, len(self.trace)])
        result = frame
        start = self.micro
        elapsed = 0
        for step in range(32):
            packet = {
                "event": kind,
                "ack": ack,
                "time": now + elapsed,
                "result": result,
                "remaining_calls": self.left,
            }
            if step == 0 and hasattr(self.campaign, "review_due"):
                packet["review_due"] = self.campaign.review_due(frame, kind)
            command = self.exchange(json.loads(pack(packet)))
            need(
                type(command) is dict
                and command.get("ack") == ack
                and set(command) <= {"ack", "op", "data"}
                and "op" in command,
                "stale cursor",
            )
            op = command["op"]
            arg = command.get("data")
            self.trace.append((digest(packet), command))
            self.micro += 1000
            if op == "act":
                return (
                    Choice.model_validate(arg),
                    elapsed,
                    (self.micro + 9999) // 10000 - (start + 9999) // 10000,
                )
            if op == "sql":
                result = self.read(arg)
            elif op == "http":
                need(arg in ("/current", "/limits"), "unknown resource")
                result = (
                    frame
                    if arg == "/current"
                    else {"tokens": self.tokens, "calls": self.left}
                )
            elif op == "mail":
                result = self.read(
                    "select body from events where kind='exception' order by n desc limit 10"
                )
            elif op == "timer":
                need(
                    type(arg) == int and 1 <= arg <= 43200 and len(self.due) < 1000,
                    "timer",
                )
                self.due.append(now + elapsed + arg)
                result = "scheduled"
            elif op == "poll":
                need(isinstance(arg, str) and arg in self.pending, "unknown ticket")
                if now + elapsed >= self.pending[arg]:
                    del self.pending[arg]
                    result = self.answers.pop(arg)
                else:
                    result = {"status": "pending"}
            elif op in ("infer", "infer_async"):
                need(type(arg) == str and len(arg) <= 8192, "input")
                request = [ack, step, arg]
                if hasattr(self.campaign, "infer"):
                    need(self.left > 0, "call cap")
                    receipt, answer = self.campaign.infer(
                        self.cell, request, now + elapsed
                    )
                    extra = getattr(self.campaign, "usage", [])[len(self.usage) : -1]
                    need(len(extra) < self.left, "query cap")
                    for row in extra:
                        self.tokens -= sum(
                            row[k] for k in ("fresh", "cached", "output")
                        )
                        self.limit -= row["cost_micro"]
                        self.left -= 1
                        self.usage.append(row)
                        elapsed += 1
                    self.tokens -= sum(
                        receipt[k] for k in ("fresh", "cached", "output")
                    )
                    self.limit -= receipt["cost_micro"]
                    # Provider costs are deducted separately by the examiner.
                else:
                    units = len(arg.encode())
                    charge = (units * 5 + 20 * 8) * self.mult
                    if self.left <= 0 or self.tokens < units + 8 or charge > self.limit:
                        result = {"status": "exhausted"}
                        continue
                    self.limit -= charge
                    self.tokens -= units + 8
                    self.micro += charge
                    receipt = self.campaign.reserve(
                        self.cell, request, now + elapsed, self.mult
                    )
                    answer = {"fixture": "review"}
                self.left -= 1
                self.usage.append(receipt)
                if op == "infer_async":
                    self.answers[receipt["id"]] = answer
                    self.pending[receipt["id"]] = receipt["finish"]
                    self.due.append(receipt["finish"])
                    result = {"ticket": receipt["id"]}
                else:
                    elapsed += 1
                    result = answer
            else:
                raise ValueError("unknown operation")
        raise ValueError("handler allowance")
