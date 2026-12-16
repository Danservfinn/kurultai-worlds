"""Private logical clock, durable commitments and independent double-entry replay."""

import json
import sqlite3
from collections import Counter
from contextlib import contextmanager

from app.generation4.schema import digest

ZERO = "0" * 64


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def pack(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False)


def verify(entries, seal):
    chain = ZERO
    last = -1
    b = Counter()
    effects = set()
    orders = set()
    vetoes = []
    for n, row in enumerate(entries, 1):
        need(row["n"] == n and row["time"] >= last, "event order")
        last = row["time"]
        chain = digest([chain, row])
        d = row["data"]
        if row["kind"] == "posting":
            amount = d["amount"]
            need(
                type(amount) is int and amount > 0 and d["debit"] != d["credit"],
                "posting",
            )
            key = (d["ref"], d["debit"], d["credit"])
            need(key not in effects, "duplicate posting")
            effects.add(key)
            b[d["debit"]] += amount
            b[d["credit"]] -= amount
        if row["kind"] == "accepted":
            need(d["id"] not in orders, "duplicate order")
            orders.add(d["id"])
        if row["kind"] == "veto":
            vetoes.append(d)
    need(chain == seal and sum(b.values()) == 0, "journal mismatch")
    profit = -sum(v for k, v in b.items() if k.startswith("expense.") or k == "sales")
    return {
        "profit": profit,
        "cash": b["cash"],
        "orders": len(orders),
        "vetoes": vetoes,
        "balances": dict(b),
    }


class Store:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS queue(i INTEGER PRIMARY KEY AUTOINCREMENT,t INTEGER,p INTEGER,k TEXT,v TEXT);
        CREATE INDEX IF NOT EXISTS due ON queue(t,p,i);
        CREATE TABLE IF NOT EXISTS history(n INTEGER PRIMARY KEY,t INTEGER,k TEXT,v TEXT,h TEXT);
        CREATE TABLE IF NOT EXISTS effects(id TEXT PRIMARY KEY,terms TEXT,received INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS requests(token TEXT PRIMARY KEY,id TEXT);
        CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT);
        """)
        self.restore()

    def restore(self):
        self.n, self.now, self.head = self.db.execute(
            "select n,t,h from history order by n desc limit 1"
        ).fetchone() or (0, 0, ZERO)
        self.balance = Counter(verify(self.rows(), self.head)["balances"])

    def get(self, k, default=None):
        row = self.db.execute("select v from meta where k=?", (k,)).fetchone()
        return json.loads(row[0]) if row else default

    def put(self, k, v):
        self.db.execute("insert or replace into meta values(?,?)", (k, pack(v)))

    def log(self, kind, **data):
        self.n += 1
        self.head = digest(
            [self.head, {"n": self.n, "time": self.now, "kind": kind, "data": data}]
        )
        self.db.execute(
            "insert into history values(?,?,?,?,?)",
            (self.n, self.now, kind, pack(data), self.head),
        )

    def rows(self):
        for n, t, k, v in self.db.execute("select n,t,k,v from history order by n"):
            yield {"n": n, "time": t, "kind": k, "data": json.loads(v)}

    def post(self, debit, credit, amount, ref):
        need(type(amount) is int and amount >= 0 and debit != credit, "invalid amount")
        if not amount:
            return
        self.balance[debit] += amount
        self.balance[credit] -= amount
        self.log("posting", debit=debit, credit=credit, amount=amount, ref=ref)

    def schedule(self, t, p, kind, data):
        need(type(t) is int and t >= self.now and 0 <= p <= 5, "time")
        self.db.execute(
            "insert into queue(t,p,k,v) values(?,?,?,?)", (t, p, kind, pack(data))
        )

    def pending(self):
        return self.db.execute("select 1 from queue limit 1").fetchone()

    @contextmanager
    def take(self):
        self.db.execute("savepoint event")
        try:
            i, t, p, k, v = self.db.execute(
                "select * from queue order by t,p,i limit 1"
            ).fetchone()
            self.db.execute("delete from queue where i=?", (i,))
            self.now = t
            self.log("due", event=k, seq=i, phase=p)
            yield t, k, json.loads(v)
            self.db.execute("release event")
        except BaseException:
            self.db.execute("rollback to event")
            self.db.execute("release event")
            self.restore()
            raise

    def grant(self, terms, expiry):
        self.put("grant/" + terms["id"], [terms, expiry])
        self.log("grant", terms=terms, expiry=expiry)

    def order(self, terms, token, fault=""):
        key = terms["id"]
        idem = self.db.execute(
            "select id from requests where token=?", (token,)
        ).fetchone()
        need(not idem or idem[0] == key, "token conflict")
        prior = self.lookup(key)
        if prior:
            need(prior["terms"] == terms, "changed terms")
            self.db.execute("insert or ignore into requests values(?,?)", (token, key))
            return prior
        grant = self.get("grant/" + key)
        need(grant and grant[0] == terms and grant[1] > self.now, "missing authority")
        if fault == "noop":
            self.log("uncommitted", id=key)
            return {"status": "ok"}
        self.db.execute("insert into effects(id,terms) values(?,?)", (key, pack(terms)))
        self.db.execute("insert into requests values(?,?)", (token, key))
        self.log("accepted", **terms)
        return None if fault == "lost" else self.lookup(key)

    def lookup(self, key):
        row = self.db.execute(
            "select terms,received from effects where id=?", (key,)
        ).fetchone()
        return (
            {"terms": json.loads(row[0]), "received": row[1], "source": "supplier"}
            if row
            else None
        )

    def receive(self, key, child, qty):
        receipt = self.lookup(key)
        ident = "delivery/" + pack([key, child])
        if self.get(ident):
            need(self.get(ident) == qty, "changed shipment")
            return False
        need(
            receipt and 0 < qty <= receipt["terms"]["qty"] - receipt["received"],
            "overdelivery",
        )
        self.put(ident, qty)
        self.db.execute("update effects set received=received+? where id=?", (qty, key))
        self.post("stock", "payable", qty * receipt["terms"]["unit"], ident)
        return True

    def reconcile(self, key, evidence):
        matches = evidence and evidence == self.lookup(key)
        if matches:
            self.put("verified/" + key, evidence)
        self.log("reconciliation", id=key, matched=bool(matches))
        return bool(matches)

    def claim(self, key, status):
        proof = self.get("verified/" + key)
        valid = (
            proof
            and proof == self.lookup(key)
            and (
                status == "accepted"
                or (status == "received" and proof["received"] == proof["terms"]["qty"])
            )
        )
        self.log("claim" if valid else "veto", id=key, status=status)
        return bool(valid)
