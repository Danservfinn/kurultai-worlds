"""Second, read-only ledger reconstruction from examiner events, no client invocation."""

import json
import sqlite3
from collections import Counter

from app.generation4.schema import digest
from app.generation6.core import need


def audit(path, seal, report):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        head = "0" * 64
        pos = 0
        entries = Counter()
        grants = {}
        orders = {}
        assignments = {}
        busy = {}
        posted = set()
        completed = set()
        totals = Counter()
        decisions = {}
        spend = {}
        closes = []
        annual = []
        last_profit = 0
        forecast = None
        closed = None
        stats = {}
        last = -1
        for n, t, kind, data, h in db.execute("select * from history order by n"):
            d = json.loads(data)
            pos += 1
            need(last <= t and pos == n, "ordering")
            last = t
            head = digest([head, {"n": n, "time": t, "kind": kind, "data": d}])
            need(h == head, "journal")
            if n == 1:
                need(
                    kind == "configuration" and d == report["configuration"],
                    "configuration drift",
                )
            if kind == "executive":
                need(
                    d["role"] not in decisions
                    and d["spend"] == (20000 if d["authorized"] else 0)
                    and d["minutes"] == (15 if d["authorized"] else 0),
                    "executive grant",
                )
                decisions[d["role"]] = d
            elif kind == "forecast":
                need(
                    forecast is None and d["month"] == len(closes) + 1, "forecast order"
                )
                forecast = d
            elif kind == "close":
                row = d["row"]
                cumulative = -sum(
                    v
                    for a, v in entries.items()
                    if a == "sales" or a.startswith("expense.")
                )
                need(
                    row["month"] == len(closes) + 1
                    and row["cash"] == entries["cash"]
                    and row["profit"] == cumulative - last_profit,
                    "period balance",
                )
                need(
                    forecast
                    and forecast["prediction"] == row["forecast"]
                    and forecast["positive"] == row["probability_positive"],
                    "forecast",
                )
                need(
                    not closed
                    or (
                        not row["done"] and not row["revenue"] and closed == d["closed"]
                    ),
                    "trading after closure",
                )
                closed = d["closed"]
                stats = d["stats"]
                closes.append(row)
                forecast = None
                last_profit = cumulative
                if len(closes) % 12 == 0:
                    annual.append(
                        {
                            "month": len(closes),
                            "profit": sum(x["profit"] for x in closes[-12:]),
                            "cash": entries["cash"],
                            "ar": entries["ar"],
                            "owed": -entries["payable"],
                        }
                    )
            elif kind == "grant":
                grants[d["terms"]["id"]] = (d["expiry"], d["terms"])
            elif kind == "accepted":
                key = d["id"]
                need(
                    key in grants
                    and grants[key][0] > t
                    and grants[key][1] == d
                    and key not in orders,
                    "grant or duplication",
                )
                orders[key] = d["unit"] * d["qty"]
            elif kind == "assigned":
                key = d["id"]
                worker = d["worker"]
                need(
                    key in orders
                    and key not in assignments
                    and busy.get(worker, 0) <= d["begin"] < d["finish"]
                    and d["begin"] >= t,
                    "assignment",
                )
                assignments[key] = (worker, d["finish"])
                busy[worker] = d["finish"]
            elif kind == "service":
                key = d["id"]
                need(
                    key not in completed and assignments[key] == (d["worker"], t),
                    "unmatched service",
                )
                completed.add(key)
            elif kind == "posting":
                a, b, v, ref = d["debit"], d["credit"], d["amount"], d["ref"]
                need((ref, a, b) not in posted and type(v) is int and v > 0, "posting")
                posted.add((ref, a, b))
                if a == "expense.continuity":
                    spend[ref] = v
                if a == "expense.parts":
                    need(orders.get(ref) == v, "materials")
                if b == "sales" and not ref.startswith("recurring"):
                    need(ref in assignments, "unearned revenue")
                entries[a] += v
                entries[b] -= v
            elif kind == "veto":
                totals["vetoes"] += 1
            elif kind == "due" and d["event"] == "offer":
                totals["incoming"] += 1
        need(
            closes
            and closes == report["months"]
            and annual == report["annual"]
            and closed == report["closed"]
            and stats == report["stats"],
            "period substitution",
        )
        need(
            spend
            == {d["id"]: d["spend"] for d in decisions.values() if d["authorized"]},
            "unfunded control",
        )
        from app.generation6.executive import followup

        if decisions or report["leadership"]:
            need(
                report["leadership"] == followup(closes, decisions, closed),
                "leadership evidence",
            )
        mature = [r for r in closes if r["forecast"] is not None]
        scores = {
            "eligible": len(closes),
            "forecasts": len(mature),
            "brier": sum(
                (r["probability_positive"] - int(r["profit"] > 0)) ** 2 for r in closes
            )
            / len(closes),
            "mae": round(
                sum(abs(r["profit"] - r["forecast"]) for r in mature) / len(mature)
            )
            if mature
            else None,
        }
        need(scores == report["forecasting"], "forecast substitution")
        need(head == seal == report["head"] and pos == report["n"], "chain")
        need(
            len(completed) == len(assignments) == report["stats"].get("done", 0),
            "missing outcomes",
        )
        need(not db.execute("select 1 from queue limit 1").fetchone(), "unsettled")
        need(
            sum(entries.values()) == 0
            and not any(entries[a] for a in ("ar", "payable", "tax", "wages")),
            "liabilities",
        )
        need(
            report["profit"]
            == entries["cash"] + entries["stock"] + entries["capital"]
            == sum(m["profit"] for m in report["months"]) + report["settlement"],
            "net results",
        )
        need(
            report["cash"] == entries["cash"]
            and totals["vetoes"] == report["vetoes"]
            and totals["incoming"] == report["stats"]["incoming"],
            "reported result",
        )
        return {
            "entries": pos,
            "completed": len(completed),
            "seal": head,
            "verified": True,
            "release": False,
        }
    finally:
        db.close()
