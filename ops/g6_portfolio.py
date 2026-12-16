"""Offline continuity check. No entrants or provider credentials."""

import json

from app.generation5.calibration import History, backtest
from app.generation6.world import PROFILES, Recipe, run


def history(series):
    actual = []
    projections = []
    for row in series:
        m = row["month"]
        projection = {
            k: sum(x[k] for x in actual[-3:]) // max(1, min(3, len(actual)))
            for k in ("revenue", "profit", "cash", "effort", "missed")
        }
        if m > 1 and projection["profit"] != row["forecast"]:
            raise ValueError("forecast changed")
        projections.append({**projection, "month": m, "issued": m - 1})
        actual.append(
            {k: row[k] for k in ("month", "revenue", "profit", "cash", "missed")}
            | {"effort": row["owner_minutes"]}
        )
    return actual, projections


def check(executive=False):
    actual = {}
    forecasts = {}
    rows = {}
    for name in PROFILES:
        recipe = Recipe(company=name, months=60, executive=executive)
        result = run(recipe)
        if [r["month"] for r in result["annual"]] != [12, 24, 36, 48, 60]:
            raise ValueError(f"{name} incomplete annual reports")
        if [m["month"] for m in result["months"]] != list(range(1, 61)):
            raise ValueError(f"{name} incomplete continuity")
        if (
            sum(r["profit"] for r in result["months"]) + result["settlement"]
            != result["profit"]
        ):
            raise ValueError(f"{name} settlement mismatch")
        if result["closed"] and any(
            m["done"] or m["revenue"] for m in result["months"][result["closed"] :]
        ):
            raise ValueError(f"{name} traded after closure")
        actual[name], forecasts[name] = history(result["months"])
        rows[name] = {
            key: result[key]
            for key in (
                "annual",
                "leadership",
                "closed",
                "head",
                "n",
                "stats",
                "profit",
                "settlement",
                "vetoes",
                "forecasting",
            )
        }
    calibration = backtest(
        History(source="synthetic", actuals=actual, forecasts=forecasts)
    )
    for name, row in rows.items():
        calibration["companies"][name]["continuing_business_eligible"] = (
            row["closed"] is None
        )
    return {
        "calibration": calibration,
        "executive": executive,
        "synthetic": True,
        "release": False,
        "continuity": rows,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--executive", action="store_true")
    print(json.dumps(check(parser.parse_args().executive), indent=2))
