"""Validate the fixed cell mandate. Never accept authority via a model reply."""

from .kernel import integer
from .language import check

ACTIONS = {"quote", "expedite", "overtime", "assign", "review"}
LIMITS = {
    "expires",
    "max_calls",
    "max_effects",
    "max_total_cents",
    "max_quote_cents",
    "tier2_limit",
    "probation_cents",
    "review_minutes",
    "min_price",
    "max_price",
}


def validate(p):
    if p == {}:
        return
    check(
        type(p) is dict
        and set(p) - {"failover"}
        == LIMITS | {"source", "companies", "roles", "allow", "tiers"}
    )
    check(type(p["source"]) is str and p["source"] and len(p["source"]) <= 128)
    check(type(p.get("failover", False)) is bool)
    check(all(integer(p[key], 1) for key in LIMITS))
    check(70 <= p["min_price"] <= p["max_price"] <= 140)
    for field in ("companies", "roles", "allow"):
        check(
            type(p[field]) is list
            and 0 < len(p[field]) <= 32
            and all(type(x) is str and 0 < len(x) <= 64 for x in p[field])
        )
    check(set(p["roles"]) <= {"handler", "model"} and set(p["allow"]) <= ACTIONS)
    check(type(p["tiers"]) is dict and set(p["tiers"]) <= ACTIONS)
    check(all(integer(t, 1, 3) for t in p["tiers"].values()))
