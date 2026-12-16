"""Durable replay for stateless synthetic clients. Never replay external work."""

import json
import sqlite3

from app.generation4.schema import digest
from app.generation6.core import need, pack
from app.generation6.world import run

from .runtime import Bridge
from .study import fingerprint


def resume(recipe, exchange, checkpoint, *, client_id, output=":memory:"):
    """Reconstruct from tick zero into a fresh examiner store on each attempt."""
    db = sqlite3.connect(checkpoint)
    try:
        db.execute("pragma synchronous=FULL")
        db.execute(
            "create table if not exists commands(n integer primary key, request text, answer text, head text)"
        )
        db.execute(
            "create table if not exists config(id integer primary key, stamp text)"
        )
        stamp = digest([fingerprint(), recipe.model_dump(), client_id])
        db.execute("insert or ignore into config values(1,?)", (stamp,))
        db.commit()
        need(
            db.execute("select stamp from config").fetchall() == [(stamp,)],
            "checkpoint drift",
        )
        count, last = db.execute(
            "select count(*), coalesce(max(n),0) from commands"
        ).fetchone()
        need(count == last, "checkpoint gap")
        index = 0
        head = stamp

        def recover(packet):
            nonlocal index, head
            index += 1
            key = digest(packet)
            if index <= count:
                req, encoded, seal = db.execute(
                    "select request,answer,head from commands where n=?", (index,)
                ).fetchone()
                need(
                    req == key and digest([head, index, key, encoded]) == seal,
                    "checkpoint corruption",
                )
                head = seal
                return json.loads(encoded)
            answer = exchange(packet)
            need(answer.get("ack") == packet["ack"], "cursor")
            raw = pack(answer)
            head = digest([head, index, key, raw])
            with db:
                db.execute(
                    "insert into commands values(?,?,?,?)", (index, key, raw, head)
                )
            return answer

        bridge = Bridge(recover, price=recipe.price)
        try:
            result = run(recipe, bridge, path=output, replay=True)
            need(index >= count, "extra checkpoint commands")
            return result
        finally:
            bridge.db.close()
    finally:
        db.close()
