"""Campaign-owned reservations for synthetic, virtual-time inference."""

import sqlite3

from app.generation4.schema import digest
from app.generation6.core import need, pack


class Campaign:
    def __init__(self, path=":memory:", *, calls, tokens, micro):
        limits = (calls, tokens, micro)
        need(all(type(v) is int and v >= 0 for v in limits), "invalid campaign budget")
        self.db = sqlite3.connect(path)
        with self.db:
            self.db.execute(
                "create table if not exists budget(id integer primary key, stamp text,calls int,tokens int,micro int)"
            )
            self.db.execute(
                "create table if not exists receipts(id text primary key,cell text,body text)"
            )
            self.db.execute(
                "insert or ignore into budget values(1,?,?,?,?)",
                (digest(limits), *limits),
            )
            need(
                self.db.execute("select stamp from budget").fetchone()
                == (digest(limits),),
                "budget changed",
            )

    def reserve(self, cell, request, now, mult):
        key = digest([cell, request])
        units = len(request[-1].encode())
        fee = (units * 5 + 8 * 20) * mult
        receipt = {
            "id": key,
            "cell": cell,
            "request": digest(request),
            "input_bytes": units,
            "output_units": 8,
            "cost_micro": fee,
            "finish": now + 1,
            "synthetic": True,
            "response": digest({"fixture": "review"}),
        }
        with self.db:
            update = self.db.execute(
                "update budget set calls=calls-1,tokens=tokens-?,micro=micro-? where calls>0 and tokens>=? and micro>=?",
                (units + 8, fee, units + 8, fee),
            )
            need(update.rowcount == 1, "campaign exhausted")
            self.db.execute(
                "insert into receipts values(?,?,?)", (key, cell, pack(receipt))
            )
        return receipt

    def reconcile(self, cell, usage, mult):
        actual = [
            x[0]
            for x in self.db.execute(
                "select body from receipts where cell=? order by rowid", (cell,)
            )
        ]
        need(actual == [pack(row) for row in usage], "unmatched receipt")
        for row in usage:
            need(
                row["cost_micro"] == (row["input_bytes"] * 5 + 160) * mult,
                "usage mismatch",
            )
        return sum(row["cost_micro"] for row in usage)
