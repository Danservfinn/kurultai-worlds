"""Enumerate the executive surface without confusing the two simulations."""

from app.generation5.executives import CHALLENGES, SEATS
from app.generation5.schema import DOMAINS, Recipe
from app.generation5.studio import generate
from app.generation6.executive import CHANNEL
from app.generation6.world import PROFILES, run
from app.generation6.world import Recipe as Operations


def matrix():
    reference = generate(Recipe(portfolio="all", conditions="executive"))["proposal"][
        "companies"
    ]
    fields = {
        "CEO": "owner_minutes",
        "CFO": "cash",
        "COO": "missed",
        "CHRO": "staff",
        "Revenue": "revenue",
        "Growth": "incoming",
        "CX": "done",
        "Strategy": "rival",
        "Accounting": "profit",
    }
    return [
        {
            "company": k,
            "role": role,
            "name": seat[0],
            "authority": "owner approval, cash and 15 available minutes",
            "channel": CHANNEL[role],
            "decision": seat[1],
            "tradeoff": "$200 continuity spend versus conditional operational disruption",
            "risk": CHALLENGES[role][0],
            "g5_summary": reference[k]["executive"][role],
            "g6_monthly_proxy": fields.get(role),
            "g6_qualified": False,
        }
        for k in PROFILES
        for role, seat in SEATS.items()
    ]


def supplement(ordinary):
    if not ordinary["executive"]:
        raise ValueError("require executive controls")
    rows = matrix()
    extra = {}
    for name, company in ordinary["continuity"].items():
        if company["closed"]:
            recipe = Operations(
                company=name, months=60, executive=True, opening_cents=500000000
            )
            outcome = run(recipe)
            extra[name] = {
                "recipe": recipe.model_dump(),
                "head": outcome["head"],
                "cases": outcome["leadership"],
            }
    for row in rows:
        company, role = row["company"], row["role"]
        row["ordinary"] = ordinary["continuity"][company]["leadership"][role]
        if company in extra:
            row["stress"] = extra[company]["cases"][role]
    return {"domains": DOMAINS, "cells": rows, "supplement": extra, "release": False}


if __name__ == "__main__":
    import json
    import sys
    from pathlib import Path

    print(
        json.dumps(
            supplement(json.loads(Path(sys.argv[1]).read_text()))
            if sys.argv[1:]
            else {"domains": DOMAINS, "cells": matrix()},
            indent=2,
        )
    )
