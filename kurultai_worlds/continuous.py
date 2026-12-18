"""Offline Generation 8 SDK. Use only trusted local Python responders."""

import json
from dataclasses import asdict
from html import escape
from pathlib import Path

from app.generation8.assurance import (
    annual,
    backtest,
    experiment,
    panel,
    prepare_transfer,
    preview,
    trace,
    transfer,
)
from app.generation8.evaluation import (
    adjudicate,
    audit,
    compare,
    confidence,
    forecast,
    grades,
    replay,
)
from app.generation8.model import Reference, Scripted, digest
from app.generation8.runtime import FEEDS, Company, Pending
from kurultai_worlds.responder import Intent, Response
from kurultai_worlds.wire import Frame, Kind, Session, decode

__all__ = [
    "Company",
    "Pending",
    "Reference",
    "Scripted",
    "WireOperator",
    "adjudicate",
    "annual",
    "audit",
    "backtest",
    "compare",
    "confidence",
    "experiment",
    "forecast",
    "grades",
    "panel",
    "prepare_transfer",
    "replay",
    "report",
    "trace",
    "transfer",
]


class WireOperator:
    """A trusted transport exchanges one correlated, capability-checked turn."""

    def __init__(self, exchange, capabilities=("respond",), *, operator_id=None):
        self.operator_id = operator_id or [
            getattr(exchange, "__module__", ""),
            getattr(exchange, "__qualname__", type(exchange).__qualname__),
        ]
        self.exchange = exchange
        self.capabilities = frozenset(capabilities)
        if "respond" not in self.capabilities or self.capabilities - {
            "respond",
            "tools",
            "cancel",
        }:
            raise ValueError("unsupported capability")

    def respond(self, obs):
        pin = digest(asdict(obs))
        session = Session(pin, turn=obs.turn, capabilities=self.capabilities)
        hello = decode(
            self.exchange(
                Frame(
                    Kind.HELLO,
                    pin,
                    obs.turn,
                    0,
                    {"capabilities": sorted(self.capabilities)},
                ).encode()
            )
        )
        if (
            hello.session != pin
            or hello.kind != Kind.HELLO
            or "respond" not in hello.body.get("capabilities", [])
        ):
            raise ValueError("unsupported")
        session.accept(hello)
        packet = session.send(Kind.OBSERVATION, asdict(obs))
        reply = decode(self.exchange(packet.encode()))
        if (
            reply.session != pin
            or reply.kind != Kind.REPLY
            or reply.sequence <= hello.sequence
        ):
            raise ValueError("wrong session")
        session.accept(reply)
        if (
            set(reply.body) != {"operation", "params"}
            or not isinstance(reply.body["params"], dict)
            or not isinstance(reply.body["operation"], str)
        ):
            raise ValueError("unexpected reply fields")
        return Response(
            intents=(
                Intent(reply.body["operation"], obs.view["id"], reply.body["params"]),
            )
        )


def report(w, path):
    summary = audit(w)
    items = []
    from collections import deque

    for at, event, data in reversed(deque(trace(w, "owner"), maxlen=500)):
        items.append(
            f"<tr><td>{at}</td><td>{escape(event)}</td><td>{escape(str(data))}</td></tr>"
        )
    cards = "".join(
        f"<section>{k.title()}<h2>{v:,}</h2></section>"
        for k, v in [
            ("Day", summary["day"]),
            ("Calls", w.state["calls"]),
            ("Served", w.state["served"]),
            ("Profit in cents", summary["profit"]),
        ]
    )
    Path(path).write_text(
        """<!doctype html><meta charset="utf-8"><title>Oak City Air | Worlds</title>
 <style>body{font:16px system-ui;max-width:940px;margin:5% auto;color:#123540;background:#f5f7f3;padding:15px}
 main{display:flex;flex-wrap:wrap;gap:12px}section{background:#143840;color:white;flex:1;padding:18px;border-radius:12px}
 table{width:100%;text-align:left}td,th{border-bottom:1px solid #cadae0;padding:12px;overflow-wrap:anywhere;max-width:45vw}input{padding:12px;width:90%}</style>
 <small>WORLDS / GENERATION 8 · OFFLINE SIMULATION</small><h1>Oak City Air</h1><main>"""
        + cards
        + "</main>"
        + preview(w)
        + """
 <h2>Decision timeline</h2><p>Latest 500 decisions and receipts · UTC seconds</p><input aria-label="Filter" placeholder="Filter by incident, receipt or decision" oninput="for(let r of document.querySelectorAll('tbody tr'))r.hidden=!r.textContent.toLowerCase().includes(this.value.toLowerCase())"><table><thead><tr><th>Time</th><th>Event</th><th>Reference</th></tr></thead><tbody>"""
        + "".join(items)
        + "</tbody></table>"
    )


def main():
    import argparse

    p = argparse.ArgumentParser(
        description="Offline Oak City Air controls. No live dispatch."
    )
    p.add_argument("file", type=Path)
    p.add_argument(
        "command",
        choices=[
            "create",
            "advance",
            "verify",
            "fork",
            "replay",
            "timeline",
            "forecast",
            "grades",
        ],
    )
    p.add_argument("--days", type=int, default=1)
    p.add_argument("--feeds", nargs="*", choices=sorted(FEEDS))
    p.add_argument("--output", type=Path)
    p.add_argument("--limit", type=int)
    args = p.parse_args()
    if (args.command == "create") == args.file.exists():
        p.error("use create once, then select an existing study")
    w = Company(args.file, feeds=args.feeds, limit=args.limit)
    try:
        if args.command == "advance":
            w.days(args.days)
        elif args.command == "forecast":
            print(json.dumps(forecast(w, args.days)))
            return
        elif args.command == "grades":
            print(json.dumps(list(grades(w))))
            return
        elif args.command in ("fork", "replay", "timeline"):
            if not args.output or args.output.exists():
                p.error("provide a fresh output")
            if args.command == "fork":
                w.fork(args.output).close()
            elif args.command == "replay":
                print(json.dumps(replay(w, args.output)))
                return
            else:
                report(w, args.output)
        print(json.dumps(audit(w)))
    finally:
        w.close()


if __name__ == "__main__":
    main()
