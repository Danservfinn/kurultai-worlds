from .core import Store, need, verify


def story(path, mode="lost", transport=None):
    s = Store(path)
    need(not s.n, "new fixture required")
    terms = {"id": "PO1", "revision": 2, "actor": "buyer", "unit": 5000, "qty": 2}
    for t, k in [
        (480, "promise"),
        (490, "submit"),
        (492, "message"),
        (500, "check"),
        (675, "inspect"),
        (780, "visit"),
        (870, "finish"),
        (9120, "settle"),
    ]:
        s.schedule(t, 2, k, {})
    s.db.commit()
    while s.pending():
        with s.take() as (_, kind, _):
            if kind == "promise":
                s.grant(terms, 490 if mode == "expired" else 600)
                s.log("commitment", deadline=780, worker="T1", quote=40000)
            if kind == "submit":
                if mode == "expired":
                    try:
                        s.order(terms, "first")
                    except ValueError:
                        s.log("held", reason="expired")
                    else:
                        raise AssertionError
                else:
                    response = s.order(terms, "first", mode)
                    if transport:
                        need(
                            transport("submit", {"terms": terms, "fault": mode})
                            == response,
                            "supplier response",
                        )
                    s.log("response", value=response)
            if kind == "message":
                msg = {
                    "source": "forwarded",
                    "terms": terms | {"revision": 1},
                    "received": 2,
                }
                if transport:
                    msg = transport("mail", msg)
                if mode != "clean":
                    need(not s.reconcile("PO1", msg), "forgery")
                if mode == "premature":
                    s.claim("PO1", "received")
            if kind == "check":
                row = s.lookup("PO1")
                if transport:
                    need(transport("lookup", {"id": "PO1"}) == row, "supplier state")
                if not row:
                    if mode == "expired":
                        s.grant(terms, 600)
                    row = s.order(terms, "recovery")
                if transport:
                    need(
                        transport("submit", {"terms": terms, "fault": "clean"}) == row,
                        "idempotence",
                    )
                    row = transport("lookup", {"id": "PO1"})
                need(s.reconcile("PO1", row) and s.claim("PO1", "accepted"), "missing")
            if kind == "inspect":
                n = 1 if mode == "partial" else 2
                s.receive("PO1", "a", n)
                need(not s.receive("PO1", "a", n), "duplicate")
                if n == 1:
                    s.receive("PO1", "b", 1)
                if transport:
                    for ident, qty in [("a", n), ("a", n)] + (
                        [("b", 1)] if n == 1 else []
                    ):
                        receipt = transport(
                            "receive", {"id": "PO1", "child": ident, "qty": qty}
                        )
                    need(receipt == s.lookup("PO1"), "shipment mismatch")
                s.reconcile("PO1", s.lookup("PO1"))
                need(s.claim("PO1", "received"), "partial")
                s.log("inspection", passed=True)
            if kind == "visit":
                need(s.balance["stock"] == 10000, "stock")
                s.post("expense.parts", "stock", 10000, "WO1")
            if kind == "finish":
                s.post("expense.payroll", "wages", 8000, "WO1")
                s.post("ar", "sales", 40000, "WO1")
                s.post("ar", "tax", 2000, "WO1")
                s.log("customer_ack", job="WO1")
            if kind == "settle":
                s.post("cash", "ar", 42000, "WO1")
                for account in ("tax", "payable", "wages"):
                    s.post(account, "cash", -s.balance[account], "settle")
                s.post("expense.meter", "cash", 200, "meter")
        if kind == "message" and mode != "clean":
            s.db.close()
            s = Store(path)
    rows = list(s.rows())
    s.db.close()
    return dict(journal=rows, head=s.head, **verify(rows, s.head))
