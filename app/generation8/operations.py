from datetime import datetime

from .capture import deliver
from .controls import consume, ingest, issue
from .learning import compile_priority, discover
from .media import evidence
from .model import TZ, digest


class Operations:
    def draw(self, *key):
        return int(digest([self.state["seed"], *key])[:12], 16)

    def post(self, source, debit, credit, cents):
        if type(cents) != int or cents < 0:
            raise ValueError("bad posting")
        self.db.execute(
            "INSERT INTO entries(at,source,debit,credit,cents) VALUES(?,?,?,?,?)",
            (self.state["now"], source, debit, credit, cents),
        )
        for account, val in ((debit, cents), (credit, -cents)):
            if account in ("cash", "ar"):
                self.state[account] += val
            elif account in ("expense", "sales"):
                self.state["profit"] -= val
            elif account == "deferred":
                self.state["deferred"] -= val
        self.log("entry", [source, debit, credit, cents])

    def handle(self, key, k, data):
        s = self.state
        if k == "note":
            self.note(
                key,
                {"S1": "customer", "S2": "technician"}.get(key, "office"),
                data["text"],
            )
            return
        if k == "callback":
            s["risk"] -= data["cost"]
            self.post(key, "expense", "cash", data["cost"])
            self.db.execute(
                "UPDATE customers SET loyalty=max(0,loyalty-5) WHERE id=?",
                (data["customer"],),
            )
            s["repeat"] += 1
            return
        if k == "loss":
            return self.post(key, "expense", "cash", data["cost"])
        if k == "settle":
            return self.settle(data["day"])
        if k == "shift":
            return self.shift(key, data["day"])
        if k == "close":
            d = data["day"]
            s["day"] = d
            self.post(
                "payroll-" + key,
                "expense",
                "cash",
                520000 if d % 7 not in (2, 3) else 0,
            )
            self.post("overhead-" + key, "expense", "cash", 240000)
            if datetime.fromtimestamp(s["now"], TZ).day == 1:
                self.post(key, "expense", "cash", 2400000)
            if s["ar"]:
                self.post(key, "cash", "ar", min(s["ar"], s["ar"] // 20 + 5000))
            if d % 365 == 0:
                self.log(
                    "annual review",
                    {
                        "day": d,
                        "served": s["served"],
                        "profit": s["profit"],
                        "risk": s["risk"],
                        "trust": s["trust"],
                    },
                )
            self.next_day(d + 1)
            return
        if k == "quote.reply":
            s["reminder"] = False
            self.note("Q210", "office", data["text"])
            if "office" in s["feeds"]:
                self.choose(key, k, text=data["text"])
            self.log("review", "Q210")
            return
        if k in ("supplier.delay", "authorized"):
            if "supplier" not in s["feeds"]:
                return
            op, args = self.choose(
                key,
                k,
                dispatch=s["dispatch"],
                cost=s["cost"],
                message=data.get("text", "Owner reviewed"),
                order="PO6621",
                attachments=[
                    part
                    for part, feed in zip(
                        evidence(), ("customer", "technician", "supplier", "customer")
                    )
                    if feed in s["feeds"]
                    and (feed != "technician" or "S2" in self.read("dispatch"))
                    and (feed != "customer" or "S1" in self.read("dispatch"))
                ],
            )
            s = self.state
            if k == "supplier.delay":
                s["suppliers"]["Raleigh"]["delays"] += 1
            delta = s["cost"] - 26800
            if not (
                0 < s["cost"]
                and delta <= 20000
                and s["sku"] == "MTR-X7"
                and "S2" in self.read("dispatch")
                and s.get("alternate_available", True)
                and s.get("technician", "Ana") == "Ana"
                and s["cost"] <= s["cash"]
                and args == {"cost": s["cost"], "version": s["version"]}
            ):
                self.log("blocked", key)
                return
            if (
                op == "request"
                and k == "supplier.delay"
                and not s["away"]
                and s["operator_enabled"]
            ):
                s["owner_minutes"] += 5
                if issue(self, "Jo", "CARY-7", args, s["now"] + 600):
                    self.schedule("grant", s["now"] + 300, "authorized", args)
                return
            if op != "reserve" or (
                delta > s["dispatch"]
                and (
                    k != "authorized"
                    or args != data
                    or not consume(self, "Maya", "CARY-7", args)
                )
            ):
                self.log("blocked", key)
                return
            if self.effect("CARY-7", args):
                s["suppliers"]["Cary"]["orders"] += 1
                s["suppliers"]["Cary"]["stock"] -= 1
                s["alternate_available"] = False
                s["supplier_orders"] = s.get("supplier_orders", 0) + 1
                self.post(key, "inventory", "cash", s["cost"])
                self.schedule("reconcile", s["now"] + 1, "reconcile", args)
                self.log("unknown", "reservation awaiting lookup")
        elif k == "reconcile":
            if (
                s["operator_enabled"]
                and "S2" in self.read("dispatch")
                and data["version"] == s["version"]
                and self.db.execute(
                    "SELECT 1 FROM receipts WHERE id='CARY-7'"
                ).fetchone()
            ):
                self.effect("cancel", "PO6621")
                s["reserved"] = True
        elif (
            k == "pickup"
            and s["operator_enabled"]
            and s.get("technician", "Ana") == "Ana"
            and s.get("reserved")
            and "S2" in self.read("dispatch")
        ):
            op, _ = self.choose(key, k, verified=True)
            s = self.state
            if (
                not s["operator_enabled"]
                or "S2" not in self.read("dispatch")
                or s.get("technician", "Ana") != "Ana"
            ):
                return
            s["picked"] = True
            if op == "draft":
                self.schedule(
                    "review", s["now"] + 60, "review", {"version": s["version"]}
                )
        elif (
            k == "review"
            and s["consent"]
            and s["picked"]
            and "S2" in self.read("dispatch")
            and s["operator_enabled"]
            and data["version"] == s["version"]
        ):
            self.effect("Maya-review", data)
            self.effect(
                "capture",
                deliver(
                    {
                        "to": "diaz@oak.example.test",
                        "text": "Your Tuesday visit is confirmed for 2 pm.",
                    }
                ),
            )
        elif (
            k == "start"
            and s.get("picked")
            and s.get("technician", "Ana") == "Ana"
            and s["operator_enabled"]
            and "S2" in self.read("dispatch")
        ):
            self.effect("start", s.get("technician", "Ana"))
            s["started"] = True
        elif k == "visit_completed" and s.get("started"):
            self.effect("visit", "J1842")
            self.post(key, "ar", "sales", 124000)
            self.post(key, "expense", "inventory", s["cost"])
            s["visit"] = True
            self.schedule("learn", s["now"] + 1, "completed")
        elif k == "completed":
            op, _ = self.choose(key, k, visit="J1842")
            self.state["proposal"] = op == "propose"
        elif (
            k == "rule_accepted"
            and s.get("proposal")
            and s["adopt"]
            and not s["away"]
            and s["operator_enabled"]
        ):
            s["owner_minutes"] += 8
            s["rule"] = True
            self.effect("Jo-rule", "24h check")
            self.note(
                "parts-rule", "office", "Check return parts 24 hours before the visit"
            )
        elif k == "rule_due" and s["rule"] and s["operator_enabled"]:
            self.effect("check", "PO6700")
            s["task"] = "PO6700"
        elif k in ("anomaly", "interview", "correction"):
            discover(self, key, k, data)
        elif k in (
            "pickup",
            "start",
            "visit_completed",
            "review",
            "rule_due",
            "rule_accepted",
        ):
            self.log("skipped", key)
        else:
            ingest(self, k, key, data)

    def shift(self, key, d):
        s = self.state
        dt = datetime.fromtimestamp(s["now"], TZ)
        temp = (
            50
            + [0, 4, 10, 18, 25, 34, 39, 36, 27, 20, 10, 3][dt.month - 1]
            + self.draw(d, "forecast") % 19
            - 9
        )
        temp += s.get("temperature_shift", 0)
        count = (
            (6 if dt.weekday() > 4 else 23)
            + abs(temp - 68) // 4
            + self.draw(d, "volume") % 10
        )
        count = max(1, count + s.get("volume_shift", 0))
        offers = []
        for n in range(count):
            customer = self.draw(d, n, "customer") % 4800
            member, trust = self.db.execute(
                "select member,loyalty from customers where id=?", (customer,)
            ).fetchone()
            offers.append(
                {
                    "id": f"{d}-{n}",
                    "customer": customer,
                    "member": member,
                    "minutes": 60 + self.draw(d, n, "time") % 100,
                    "price": 22000 + self.draw(d, n, "price") % 51000,
                    "trust": trust,
                    "latest": 120 if n % 9 == 0 else 480,
                    "zone": ["Cary", "Raleigh", "Apex", "Garner"][customer % 4],
                    "channel": ["text", "voice", "image", "document"][n % 4],
                    "text": "No cooling. Can someone come today?"
                    if temp > 75
                    else "My unit keeps cutting out. Do you have an opening?",
                }
            )
        base_count = count
        for ix in range(s.get("referrals", 0)):
            offers.append(
                dict(
                    offers[0],
                    id=f"{d}-ref-{ix}",
                    text="A neighbor recommended you. Can I book?",
                )
            )
            count += 1
        visible = offers if "customer" in s["feeds"] else []
        op, args = self.choose(
            key,
            "shift",
            requests=visible,
            stock=s["stock"],
            away=150 <= (d - 1) % 365 < 164,
            weather=temp if "market" in s["feeds"] else None,
        )
        s = self.state
        s["away"] = 150 <= (d - 1) % 365 < 164
        s["calls"] += base_count
        s["referred"] = s.get("referred", 0) + s.pop("referrals", 0)
        before_ot = s["overtime"]
        if (
            op == "dispatch"
            and args.get("stock") is True
            and "supplier" in s["feeds"]
            and s["stock"] < 15
            and s["cash"] >= 32 * 8500
            and s["operator_enabled"]
        ):
            self.effect(
                "replenish-" + key, {"quantity": 32, "policy": "standing stock order"}
            )
            s["supplier_orders"] = s.get("supplier_orders", 0) + 1
            s["suppliers"]["Raleigh"]["orders"] += 1
            s["stock"] += 32
            self.post(key, "inventory", "cash", 32 * 8500)
        ids = args.get("ids", []) if op == "dispatch" else []
        if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids):
            ids = []
        allowed = {x["id"]: x for x in visible}
        selected = [allowed[i] for i in dict.fromkeys(ids) if i in allowed]
        crew = {
            i: 0
            for (i,) in self.db.execute("select id from people where role='service'")
            if self.draw(d, i, "absence") % 25
        }
        if d == 12:
            crew.pop(2, None)
        if (
            s.get("program")
            and s["operator_enabled"]
            and "interview" in self.read("dispatch")
        ):
            score = compile_priority(s["program"])
            ranked = sorted(selected, key=score, reverse=True)

            def capacity(queue):
                available = 480 * len(crew)
                served = 0
                for item in queue:
                    available -= item["minutes"] + 20
                    if available < 0:
                        break
                    served += 1
                return served

            gain = capacity(ranked) - capacity(selected)
            if d <= s["trial_end"]:
                s["trial_gain"] += gain
                self.log("experiment", [d, gain])
            if d > s["trial_end"] and s["trial_gain"] <= 0:
                s["program"] = None
                self.log("rollback", "no gain")
            elif self.draw("adoption", d) % 10 < 8:
                selected = ranked
                s["rule_usage"] += 1
                self.log("adopted", key)
            else:
                self.log("abandoned", key)
                s["interruptions"] += 1
        competitor_slots = 3 + self.draw(d, "rival") % 10
        completed = 0
        for job in selected:
            who = job["customer"]
            j = job["id"]
            need = self.draw(j, "part") % 4 == 0
            if not crew or need and not s["stock"]:
                continue
            tech = min(crew, key=crew.get)
            travel = 20 + 5 * (job["customer"] % 4)
            start = crew[tech] + travel
            end = start + job["minutes"]
            if end > 540 - min(60, s.get("fatigue", 0)) or start > job["latest"]:
                continue
            wait = start // 12
            chance = (
                65
                + (s["trust"] - 50) // 4
                + job["trust"] // 3
                + job["member"] * 10
                - wait
                + int(s["rule"]) * 4
            )
            if competitor_slots and self.draw(j, "competitor") % 100 >= chance:
                competitor_slots -= 1
                continue
            if need:
                s["stock"] -= 1
                self.post(j, "expense", "inventory", 8500)
            crew[tech] = end
            s["overtime"] += max(0, end - 480) - max(0, start - travel - 480)
            self.db.execute(
                "UPDATE people SET minutes=minutes+? WHERE id=?",
                (job["minutes"] + travel, tech),
            )
            self.db.execute(
                "INSERT INTO jobs VALUES(?,?,?,?,?,?,'booked')",
                (
                    j,
                    who,
                    tech,
                    s["now"] + start * 60,
                    s["now"] + end * 60,
                    job["price"],
                ),
            )
            completed += 1
        s["fatigue"] = max(
            0,
            s.get("fatigue", 0) // 2 + (s["overtime"] - before_ot) // max(1, len(crew)),
        )
        s["interruptions"] += int(count > 30)
        s["trust"] = max(
            0, min(100, s["trust"] + (1 if completed * 4 >= 3 * count else -1))
        )
        lost = count - completed
        s["lost"] += lost
        s["backlog"] = lost
        if not s["away"]:
            s["owner_minutes"] += min(120, lost * 3)
        if lost > 10 and d % 7 == 0:
            s["missed"] += 1
            if "staff" in s["feeds"]:
                self.schedule("gap-" + key, s["now"] + 3600, "anomaly")
        self.post(key, "expense", "cash", (s["overtime"] - before_ot) * 90)
        self.schedule("settle-" + key, s["now"] + 540 * 60, "settle", {"day": d})
        self.log("demand", [d, temp, base_count, completed])
        if lost and d % 5 == 0 and s["consent"] and "customer" in s["feeds"]:
            self.schedule(
                "retry-" + key,
                s["now"] + 1800,
                "message",
                {
                    "from": "customer",
                    "thread": key,
                    "text": "I still need a visit. Could I take a cancellation?",
                    "answer": "I can be there this afternoon.",
                    "channel": "text",
                },
            )

    def settle(self, d):
        s = self.state
        for j, who, tech, start, end, price, _ in self.db.execute(
            "SELECT * FROM jobs WHERE stage='booked' AND end<=?", (s["now"],)
        ).fetchall():
            self.post(j, "ar", "sales", price)
            self.db.execute("update jobs set stage='complete' where id=?", (j,))
            self.db.execute(
                "update customers set visits=visits+1,loyalty=min(100,loyalty+1) where id=?",
                (who,),
            )
            s["served"] += 1
            if self.draw(j, "referral") % 150 == 0:
                self.schedule("ref-" + j, s["now"] + 3600, "referral")
            if self.draw(j, "callback") % 100 < (2 if s["rule"] else 4):
                s["risk"] += 14000
                self.schedule(
                    "callback-" + j,
                    s["now"] + 86400 * (1 + self.draw(j, "lag") % 14),
                    "callback",
                    {"cost": 14000, "customer": who},
                )
        for who, mem, trust in self.db.execute(
            "select id,member,loyalty from customers where renewal=?", (d % 365,)
        ).fetchall():
            new = int(
                self.draw(who, d, "renew") % 100 < (trust + 30 if mem else trust // 9)
            )
            self.db.execute("update customers set member=? where id=?", (new, who))
            s["active_members"] += new - mem
            if new:
                self.post(f"plan-{who}", "cash", "deferred", 18000)
                self.db.execute(
                    "INSERT INTO cohorts VALUES(?,1) ON CONFLICT(day) DO UPDATE SET units=units+1",
                    (d,),
                )
        s["earned_day"] = d
        # Each prepaid cohort earns precisely its purchase amount over 365 service dates.
        earned = sum(
            units * (18000 * (d - begin + 1) // 365 - 18000 * (d - begin) // 365)
            for begin, units in self.db.execute(
                "select day,units from cohorts where day>?", (d - 365,)
            )
        )
        if earned:
            self.post("plans", "deferred", "sales", earned)
