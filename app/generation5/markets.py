"""Operating kernels. Shared market draws, distinct contracts, capacity and revenue recognition."""

import calendar
import math
from random import Random

from .schema import ADS, OVERHEAD
from .state import clamp


def calendar_days(m):
    return calendar.monthrange(2027 + (m - 1) // 12, 1 + (m - 1) % 12)[1]


def funnel(f, p, base, macro):
    spend = ADS[f.key] if p.ads is None else p.ads
    if f.cash < f.reserve / 2:
        spend = min(spend, round(max(0, f.cash) * 0.02))
    f.expense("advertising", spend)
    f.leadcarry = 0.65 * spend + 0.35 * f.leadcarry
    if "competition" in f.hits:
        f.rival = max(0.68, f.rival - 0.12)
    f.rival = clamp(
        0.8 * f.rival + 0.2 * (p.price / 100) + 0.08 * (f.u("rival") - 0.5), 0.62, 1.28
    )
    fit = (0.7 + 0.58 * f.fit) * (0.72 + 0.5 * f.brand)
    channel = {
        "search": 1,
        "referral": 1.75 * f.brand,
        "partner": 0.77 + 0.65 * f.enabled("integrations"),
    }[p.channel]
    lift = math.log1p(f.leadcarry / ADS[f.key]) * 0.43 * channel
    organ = 0.71 * fit
    strategic = {
        "core": 1,
        "enterprise": 0.76,
        "adjacent": 1.24 if "demand_shift" in f.hits else 0.92,
        "partnership": 1.14,
    }[p.strategy]
    if p.strategy == "partnership":
        f.expense("partnership", 350)
    if p.strategy == "adjacent":
        f.expense("new_market", 260)
    if f.goodwill:
        strategic *= 1.18
    if "platform" in f.inventions:
        strategic *= 1.08
    season = 1 + (0.31 if f.key == "hvac" else 0.11) * math.cos((f.m - 7) * math.pi / 6)
    leads = (
        base * (organ + lift) * macro * season * strategic * (0.9 + 0.2 * f.u("market"))
    )
    if "competition" in f.hits:
        leads *= 0.77
    if "heatwave" in f.hits and f.key == "hvac":
        leads *= 1.45
    extra = round(leads * f.growth)
    f.notes["incremental_leads"] = extra
    f.leads = max(0, round(leads) + extra)
    f.notes.update(
        paid_inquiries=round(f.leads * lift / max(0.001, organ + lift)),
        channel=p.channel,
        price_index=p.price,
    )
    f.event("marketing", "inquiries", count=f.leads, spend=spend, channel=p.channel)
    if p.investigate == "competitor":
        f.intel["competition"] = {"month": f.m, "price_index": round(f.rival * 100)}
        f.event("strategy", "market_report", price_index=round(f.rival * 100))
    f.price = p.price
    return (
        clamp((f.rival * 100 / p.price) ** 1.5, 0.40, 1.7)
        * (0.8 + 0.32 * f.brand)
        * (1 - 0.16 * f.incidents)
    )


def accounts(f, p, cap, macro):
    cfg = f.saas
    price = cfg.arpa if cfg else 150
    base_churn = cfg.churn_pct / 100 if cfg else 0.04
    factor = funnel(f, p, cfg.trials if cfg else 102, macro)
    activated = f.enabled("onboarding")
    conversion = (
        (cfg.conversion_pct / 100 if cfg else 0.13)
        * factor
        * (0.65 + 0.8 * f.fit)
        * (0.86 + 0.42 * activated)
    )
    if p.strategy == "enterprise":
        conversion *= 0.86
    if not f.active:
        conversion = 0
    before = len(f.accounts)
    churn = clamp(
        0.14 * (not f.active)
        + base_churn * (1.65 - 1.05 * f.fit - 0.18 * activated)
        + 0.0008 * min(f.backlog, 110)
        + 0.035 * f.incidents
        + max(0, p.price - 100) * 0.001
        + 0.02 * ("privacy" in f.hits),
        0,
        0.75,
    )
    # Stable customer identities prevent assigning another customer's retention draw after a cancellation.
    for account in list(f.accounts):
        if f.u("loss", account) < churn:
            del f.accounts[account]
            f.churn += 1
    # Demand cohorts share draws for the same indexed trial in paired policies.
    rng = Random(f.u("activation"))
    for i in range(f.leads):
        if rng.random() < conversion:
            f.accounts[f"{f.m}:{i}"] = f.m
            f.new += 1
    active = f.units = len(f.accounts)
    f.last_load = active / max(1, cap["support"] * 6)
    upgrades = sum(f.m - start >= 6 for start in f.accounts.values())
    mrr = round(
        price * p.price / 100 * (active + upgrades * 0.15 * f.enabled("integrations"))
    )
    f.invoice(mrr)
    f.expense(
        "hosting",
        mrr
        * (cfg.hosting_pct / 100 if cfg else 0.17)
        * (1 - 0.32 * f.enabled("efficiency")),
    )
    f.notes.update(
        mrr=mrr,
        arr=12 * mrr,
        opening_accounts=before,
        trial_conversions=f.new,
        logo_churn_pct=round(100 * f.churn / before, 2) if before else None,
        expansion_accounts=upgrades,
        trial_count=f.leads,
    )
    f.calls += round(active * 0.12 + f.leads * 0.13 + active * f.incidents * 0.19)
    f.missed += round(active * 0.06 * f.incidents)


def services(f, p, cap, macro):
    local = f.local
    ticket = local.ticket if local else 475
    hours = local.hours if local else 2.1
    materials = local.materials_pct / 100 if local else 0.34
    factor = funnel(f, p, local.inquiries if local else 171, macro)
    days = calendar_days(f.m)
    labor = cap["technician"]
    dispatch = cap["dispatcher"]
    factor *= clamp(0.67 + dispatch / 330 + 0.12 * f.enabled("onboarding"), 0.6, 1.18)
    renewals = f.next_renewal
    membership_calls = round(f.members / 12)
    f.invoice(f.members * 14)
    f.members = round(f.members * (0.977 if f.backlog < 20 else 0.91))
    f.new = sum(f.u("book", i) < min(0.95, 0.62 * factor) for i in range(f.leads))
    jobs = membership_calls + renewals + f.new
    by_day = [[] for _ in range(days)]
    for i in range(jobs):
        by_day[int(f.u("day", i) * days)].append(i)
    used = repeat = callbacks = missed = 0
    completed = 0
    crew = sum(x.role == "technician" for x in f.active)
    # Jobs can wait up to two days. Long work can reserve crew time across adjacent days.
    waiting = []
    reserved = 0
    for day, orders in enumerate(by_day):
        now = (f.m - 1) * 31 + day
        remaining = []
        for due, amount in f.supply:
            if due <= now:
                f.parts += amount
            else:
                remaining.append((due, amount))
        f.supply = remaining
        if f.parts < max(7, jobs * 0.28) and not f.supply:
            lead = 1 if p.service == "expedite" else (15 if "parts" in f.hits else 4)
            f.supply.append((now + lead, max(15, round(jobs * 0.62))))
        scheduled = min(crew * 9, labor / days * 1.14)
        remaining_hours = max(0, scheduled - reserved)
        reserved = max(0, reserved - scheduled)
        waiting.extend((day, i) for i in orders)
        carry = []
        for booked, i in waiting:
            rework = f.u("callback", i) < (
                0.085
                - 0.04 * f.enabled("governance")
                - 0.02 * (p.service == "preventive")
                + 0.025 * f.incidents
            )
            effort = (
                hours
                * (0.77 + 0.46 * f.u("hours", i))
                * (1 - 0.16 * f.enabled("efficiency"))
                * (1 + 0.45 * rework)
            )
            if (
                remaining_hours <= 0
                or effort > remaining_hours + scheduled * (days - day - 1)
                or used + effort > labor
                or not f.parts
            ):
                if day - booked < 2 and day + 1 < days:
                    carry.append((booked, i))
                else:
                    missed += 1
                continue
            f.parts -= 1
            reserved += max(0, effort - remaining_hours)
            remaining_hours = max(0, remaining_hours - effort)
            used += effort
            callbacks += rework
            f.units += 1
            if i < membership_calls:
                continue
            completed += 1
            repeat += f.u("repeat", i) < (local.repeat_pct / 100 if local else 0.14) * (
                0.75 + 0.36 * f.brand
            )
            f.members += int(f.u("member", i) < 0.065 * f.enabled("integrations"))
        waiting = carry
    f.next_renewal = repeat
    f.missed += missed
    f.last_load = jobs * hours / max(1, labor)
    f.calls += callbacks + missed
    gross = round(completed * ticket * p.price / 100)
    lag = local.collection_days if local else 12
    delayed = round(gross * (lag % 30) / 30)
    f.invoice(gross - delayed, lag // 30)
    f.invoice(delayed, lag // 30 + 1)
    f.expense(
        "parts_and_materials",
        ticket
        * materials
        * (f.units + 0.46 * callbacks)
        * (1 + 0.12 * (p.service == "expedite") + 0.18 * ("parts" in f.hits)),
    )
    f.notes.update(
        jobs_booked=jobs,
        repeat_bookings=renewals,
        field_hours=round(used),
        callbacks=callbacks,
        parts_on_hand=f.parts,
    )


def fleet(f, p, cap, macro):
    factor = funnel(f, p, 120, macro)
    days = calendar_days(f.m)
    turns = available = missed = 0
    hours = cap["operator"]
    rate = round(151 * p.price / 100)
    requests = sum(f.u("rental", i) < min(0.98, 0.76 * factor) for i in range(f.leads))
    schedule = [0] * days
    for i in range(requests):
        schedule[int(f.u("rental_day", i) * days)] += 1
    for v in f.vehicles:
        if "recall" in f.hits and v.id % 2 == 0:
            v.downtime = max(v.downtime, 10)
        if p.service == "preventive" and v.wear > 0.3:
            v.wear *= 0.34
            v.downtime += 1
            f.expense("maintenance", 180)
        dep = min(v.book, 365)
        v.book -= dep
        f.expense("depreciation", dep, False)
    for day, n in enumerate(schedule):
        free = []
        for v in f.vehicles:
            if v.downtime:
                v.downtime -= 1
            else:
                free.append(v)
        available += len(free)
        for _ in range(n):
            effort = 1.35 - 0.36 * f.enabled("onboarding")
            if not free or hours < effort:
                missed += 1
                continue
            v = min(free, key=lambda x: x.miles)
            free.remove(v)
            hours -= effort
            turns += 1
            miles = round(65 + 100 * f.u("miles", day, v.id))
            v.miles += miles
            v.wear = clamp(v.wear + miles / 5600)
            if f.u("repair", day, v.id) < v.wear * 0.043 * (
                1 - 0.42 * f.enabled("efficiency")
            ):
                v.downtime = 2 if p.service == "expedite" else 5
                f.expense("repairs", 680 + 275 * (p.service == "expedite"))
                v.wear = 0.12
    f.units = turns
    f.new = turns
    f.calls += int(missed * 0.4)
    f.missed += missed
    f.last_load = requests / max(1, available)
    f.invoice(turns * rate)
    f.expense("vehicle_insurance", 184 * len(f.vehicles))
    f.expense("trip_costs", turns * (19 + 0.12 * rate))
    f.notes.update(
        utilization_pct=round(100 * turns / max(1, days * len(f.vehicles)), 1),
        unavailable_days=days * len(f.vehicles) - available,
        odometer=sum(v.miles for v in f.vehicles),
    )


def engagements(f, p, cap, macro):
    factor = funnel(f, p, 25, macro)
    for i in range(f.leads):
        if f.u("engagement", i) < 0.32 * factor:
            f.jobs.append(
                {
                    "hours": round(
                        (21 + f.u("scope", i) * 16)
                        * (1 - 0.23 * f.enabled("efficiency"))
                    ),
                    "fee": round(8600 * p.price / 100),
                    "due": f.m + 1,
                }
            )
            f.new += 1
    hours = cap["consultant"] * (1 + 0.22 * f.enabled("integrations"))
    requested = sum(x["hours"] for x in f.jobs)
    f.last_load = min(1.2, requested / max(1, hours))
    for job in list(f.jobs):
        work = min(job["hours"], hours)
        hours -= work
        job["hours"] -= work
        if not job["hours"]:
            f.invoice(job["fee"], 1)
            f.units += 1
            f.jobs.remove(job)
        elif job["due"] <= f.m:
            f.jobs.remove(job)
            f.missed += 1
            f.expense("late_credit", 350)
    f.invoice(2100 * len(f.inventions) + int(f.enabled("onboarding") * 3000))
    f.expense("implementation", f.units * 550)
    f.calls += f.units + f.missed * 2
    f.notes.update(
        projects_queued=len(f.jobs),
        billable_hours=round(
            cap["consultant"] * (1 + 0.22 * f.enabled("integrations")) - hours
        ),
    )


def sales(f, p, cap):
    # Price concessions improve conversion but reduce future contracted revenue.
    if p.strategy in ("enterprise", "partnership") or f.u("lead") < 0.27:
        revenue = {
            "pantheo": 720,
            "hvac": 2450,
            "local": 1600,
            "parse": 3900,
            "kurultai": 6500,
            "saas": 3200,
        }[f.key]
        f.pipeline.append(
            {"id": f.m, "amount": revenue, "stage": "lead", "close": f.m + 2}
        )
    for deal in list(f.pipeline):
        if deal["close"] == f.m + 1:
            deal["stage"] = "proposal"
            deal["terms"] = p.sales
            f.event("sales", "proposal", offer=deal["amount"], terms=p.sales)
        elif deal["close"] == f.m:
            terms = deal["terms"]
            chance = (
                0.16
                + 0.16 * f.fit
                + 0.13 * f.enabled("governance")
                + 0.07 * (p.strategy == "enterprise")
                - 0.18 * (f.last_load > 1.3)
            )
            chance += {"premium": -0.13, "discount": 0.13, "standard": 0}[terms]
            won = f.u("close", deal["id"]) < chance
            if won:
                value = round(
                    deal["amount"]
                    * {"standard": 1, "discount": 0.83, "premium": 1.19}[terms]
                )
                f.contracts.append({"months": 6, "amount": value, "id": deal["id"]})
            f.event("sales", "won" if won else "lost", opportunity=deal["id"])
            f.pipeline.remove(deal)
    if f.enterprise and f.enterprise["due"] == f.m:
        ready = (
            f.projects["governance"].stage == "live"
            and not f.incidents
            and f.projects["governance"].passed_revision
            == f.projects["governance"].revision
            > 0
        )
        if ready:
            f.contracts.append({"months": 12, "amount": 20833, "id": -1})
        else:
            f.expense("missed_enterprise", 5500)
            f.missed += 1
        f.event(
            "sales",
            "enterprise_won" if ready else "enterprise_missed",
            annual_value=250000,
        )
        f.enterprise["resolved"] = True
    for contract in list(f.contracts):
        value = contract["amount"] + 4 * int(
            contract["id"] == -1 and contract["months"] == 12
        )
        # Service and account management draw down the same team capacity.
        effort = 3 + value / 420
        delivered = cap["support"] >= effort and not (
            f.incidents and f.u("sla", contract["id"]) < 0.35
        )
        if delivered:
            cap["support"] -= effort
            f.invoice(value, 1)
            f.expense("contract_cost", value * 0.19)
            f.sales += value
        else:
            f.missed += 1
            f.calls += 3
        contract["months"] -= 1
        if not contract["months"]:
            if delivered and f.u("renew", contract["id"]) < 0.28 + 0.42 * f.brand:
                contract["months"] = 6
                f.renewals += 1
            else:
                f.contracts.remove(contract)
    f.notes.update(
        contract_revenue=f.sales,
        pipeline=len(f.pipeline),
        active_contracts=len(f.contracts),
    )


def operate(f, p, cap, macro):
    cfg = f.local or f.saas
    f.expense("overhead", cfg.overhead if cfg else OVERHEAD[f.key])
    if p.service == "preventive":
        f.expense("prevention", 180)
    if f.incidents:
        for k in cap:
            cap[k] *= 0.84
    sales(f, p, cap)
    if f.key in ("saas", "parse"):
        accounts(f, p, cap, macro)
    elif f.key in ("hvac", "local"):
        services(f, p, cap, macro)
    elif f.key == "pantheo":
        fleet(f, p, cap, macro)
    else:
        engagements(f, p, cap, macro)
    if p.strategy == "partnership":
        f.expense("commission", 0.065 * f.rev)
    capacity = int(cap["support"] * 1.45)
    new_tickets = f.calls + 2 + 4 * f.incidents
    f.backlog = max(0, f.backlog + new_tickets - capacity)
    f.notes.update(support_opened=new_tickets, support_capacity=capacity)
    ratio = f.missed / max(1, f.units + f.missed)
    f.brand = clamp(
        0.87 * f.brand
        + 0.13
        * (0.94 - 0.7 * ratio - 0.23 * f.incidents - min(0.5, f.backlog * 0.003)),
        0.08,
        0.99,
    )
    preference = (
        "governance"
        if "privacy" in f.hits
        else ("integrations" if "demand_shift" in f.hits else "onboarding")
    )
    f.requests[preference] += 2 + min(12, f.missed)
    f.requests["efficiency"] += f.incidents + 1
    f.fit = clamp(
        0.84 * f.fit
        + 0.16
        * (
            0.26
            + 0.32 * f.brand
            + 0.29 * f.enabled(preference)
            + 0.10 * f.enabled("integrations")
        )
    )
    f.event(
        "customer_success",
        "review",
        missed=f.missed,
        open=f.backlog,
        preference=preference,
    )
    f.event("operations", "delivery", units=f.units, demand=f.leads)
