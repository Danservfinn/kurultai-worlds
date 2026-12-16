"""Optional synthetic leadership incidents. All costs in cents, delays in minutes."""

from app.generation5.executives import CHALLENGES, SEATS

from .core import need

# Each intervention has a resource cost and a contingent effect on actual operations.
GROUPS = {
    "delay": ("CEO", "COO", "CTO", "CHRO", "IT", "Risk", "Staff", "Transformation"),
    "collection": ("CFO", "Revenue", "Investment", "Legal", "Accounting", "Treasury"),
    "materials": ("Procurement", "Quality", "Sustainability", "Development"),
    "conversion": ("CMO", "CX", "Innovation", "Strategy", "Communications", "Growth"),
    "review": (
        "Security",
        "Privacy",
        "Compliance",
        "Audit",
        "AI",
        "Data",
        "Product",
        "Knowledge",
    ),
}
CHANNEL = {role: channel for channel, roles in GROUPS.items() for role in roles}
need(set(CHANNEL) == set(SEATS), "missing responsibility")


def prepare(month, company):
    if not 2 <= month <= 33:
        return None
    role = list(SEATS)[month - 2]
    return {
        "role": role,
        "risk": CHALLENGES[role][0],
        "decision": SEATS[role][1],
        "record": CHANNEL[role],
        "company": company,
        "id": f"exec.{month}",
        "cost": 20000,
        "attention": 15,
    }


def resolve(case, choice, away, hours, cash):
    grant = (
        choice.request_owner
        and not away
        and hours >= case["attention"]
        and cash >= case["cost"]
    )
    return {
        "id": case["id"],
        "role": case["role"],
        "authorized": grant,
        "requested": choice.request_owner,
        "spend": case["cost"] if grant else 0,
        "minutes": case["attention"] if grant else 0,
        "record": case["record"],
    }


def impact(decision, draw):
    if not decision or draw >= 0.3 or decision["authorized"]:
        return None
    return decision["record"]


def followup(rows, records, closed):
    result = {}
    for month in range(2, 34):
        role = list(SEATS)[month - 2]
        record = records.get(role)
        window = rows[month - 2 : month + 3]
        result[role] = {
            "scheduled": month,
            "exposed": record is not None,
            "decision": record,
            "followed_up": bool(
                record and len(window) == 5 and (not closed or closed > month + 3)
            ),
            "window": [
                {k: m[k] for k in ("month", "cash", "profit", "done", "missed")}
                for m in window
            ],
            "verified": False,
        }
    return result
