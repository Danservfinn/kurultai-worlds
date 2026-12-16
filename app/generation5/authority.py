"""Examiner-owned synthetic human decisions. Never grant operating authority."""

from app.generation4.schema import digest

from .schema import ROLES, WAGES, Request
from .state import Vehicle


def scope(f, r):
    # Bind the object and the material terms, then re-check liquidity separately.
    data = {"firm": f.key, "request": r.model_dump(), "person": None}
    if r.person:
        data["person"] = next(
            ((p.id, p.wage, p.level) for p in f.active if p.id == r.person), None
        )
    if r.kind == "vehicle":
        data["fleet"] = len(f.vehicles)
    if r.kind == "hire":
        data["staff"] = len(f.active)
    if r.kind == "share_invention":
        data["licenses"] = sorted(f.inventions)
    return digest(data)


def submit(f, r):
    if f.ticket:
        raise ArithmeticError("review overlap")
    body = {
        "company": f.key,
        "month": f.m,
        "request": r.model_dump(),
        "scope": scope(f, r),
    }
    f.ticket = {"id": digest(body), **body}
    f.event("governance", "review_requested", ticket=f.ticket["id"], action=r.kind)


def permitted(portfolio, f, r):
    safe = f.cash - f.reserve * (2 if portfolio.spec.reviews == "conservative" else 1)
    if f.insolvent:
        return False
    if r.kind in ("enterprise", "acquire", "share_invention") and f.issues:
        return False
    match r.kind:
        case "credit":
            return f.debt + r.amount <= 150000 and not f.distress
        case "transfer":
            return portfolio.treasury >= r.amount
        case "return_capital":
            return r.amount <= safe
        case "hire":
            return (
                r.role in ROLES[f.key]
                and f.cash
                >= (
                    f.saas.wage
                    if f.saas and r.role == "engineer"
                    else f.local.wage
                    if f.local and r.role == "technician"
                    else WAGES[r.role]
                )
                * 3
                and len(f.active) + len(f.recruit) < 40
            )
        case "vehicle":
            return f.key == "pantheo" and safe >= 32000 and len(f.vehicles) < 20
        case "promote" | "raise":
            return safe >= 6000 and any(
                p.id == r.person and p.level < 4 and p.wage < 40000 for p in f.active
            )
        case "enterprise":
            return (
                f.key in ("parse", "saas")
                and not f.enterprise
                and safe >= 6000
                and f.m <= 58
            )
        case "acquire":
            return safe >= 55000 and not f.goodwill
        case "share_invention":
            return bool(f.inventions - portfolio.shared) and safe >= 5000
        case "restructure":
            return safe >= 3500 and not f.reorganized
    return False


def apply(portfolio, f, r):
    match r.kind:
        case "transfer" | "return_capital":
            amount = r.amount if r.kind == "transfer" else -r.amount
            portfolio.treasury -= amount
            f.fund(amount)
            f.event("finance", "capital", amount=amount)
        case "credit":
            f.debt += r.amount
            f.cash += r.amount
            f.event("finance", "loan", principal=r.amount)
        case "vehicle":
            f.cash -= 32000
            f.capex += 32000
            f.vehicles.append(Vehicle(len(f.vehicles), 32000, 0.02))
            f.event("operations", "vehicle_added", fleet=len(f.vehicles))
        case "hire":
            f.expense("recruiting", 1800)
            accepted = f.u("offer", r.role) < 0.92 - 0.24 * ("poaching" in f.hits)
            if accepted:
                f.recruit.append({"role": r.role, "start": f.m + 1})
            f.event(
                "people",
                "offer_accepted" if accepted else "offer_declined",
                role=r.role,
            )
        case "raise" | "promote":
            person = next(p for p in f.active if p.id == r.person)
            person.wage = round(person.wage * 1.09)
            person.level += int(r.kind == "promote")
            person.morale = min(1, person.morale + 0.13)
            f.event("people", r.kind, person=person.id)
        case "enterprise":
            f.enterprise = {"due": f.m + 2, "resolved": False}
            f.expense("proposal", 1200)
            f.event(
                "sales",
                "enterprise_deadline",
                due=f.m + 2,
                required="tested governance",
            )
        case "acquire":
            f.cash -= 55000
            f.capex += 55000
            f.goodwill = 55000
            f.debt_hours += 95
            f.event("strategy", "acquired_book", amount=55000)
        case "share_invention":
            portfolio.shared.update(f.inventions)
            f.expense("licensing", 5000)
            f.event("knowledge", "shared", capabilities=sorted(f.inventions))
        case "restructure":
            f.expense("transition", 3500)
            f.reorganized = True
            f.knowledge_loss = min(1, f.knowledge_loss + 0.17)
            f.event("strategy", "restructured")


def review(portfolio, f, withdraw):
    if not f.ticket:
        return
    ticket = f.ticket
    f.ticket = None
    key = ticket["id"]
    if (
        key in portfolio.handled
        or digest({k: v for k, v in ticket.items() if k != "id"}) != key
    ):
        raise ArithmeticError("altered or duplicate review")
    portfolio.handled.add(key)
    r = Request.model_validate(ticket["request"])
    if withdraw:
        status = "withdrawn"
    elif (
        ticket["company"] != f.key
        or ticket["month"] != f.m - 1
        or ticket["scope"] != scope(f, r)
    ):
        status = "stale"
    elif (
        portfolio.spec.reviews == "hold"
        or portfolio.available < 2
        or "owner_away" in f.hits
    ):
        status = "expired"
    else:
        portfolio.available -= 2
        status = "approved" if permitted(portfolio, f, r) else "denied"
    f.event("governance", status, ticket=key, action=r.kind)
    if status == "approved":
        apply(portfolio, f, r)
