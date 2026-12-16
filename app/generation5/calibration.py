"""Blind final-year evaluation of archived, synthetic, one-month-ahead forecasts."""

from statistics import mean, median
from typing import Literal

from pydantic import Field, model_validator

from app.generation4.schema import Strict, digest

from .portfolio import Portfolio
from .schema import MONTHS, Company, Decision, Recipe

FIELDS = ("revenue", "profit", "cash", "effort", "missed")
CUT = MONTHS - 12


class Close(Strict):
    month: int = Field(ge=1, le=MONTHS)
    revenue: int = Field(ge=0, le=10**10)
    profit: int = Field(ge=-(10**10), le=10**10)
    cash: int = Field(ge=-(10**10), le=10**10)
    effort: int = Field(ge=0, le=10**7)
    missed: int = Field(ge=0, le=10**7)


class Projection(Close):
    issued: int = Field(ge=0, lt=MONTHS)


class History(Strict):
    source: Literal["synthetic"]
    actuals: dict[Company, list[Close]]
    forecasts: dict[Company, list[Projection]]

    @model_validator(mode="after")
    def aligned(self):
        if not self.actuals or self.forecasts.keys() != self.actuals.keys():
            raise ValueError("unmatched businesses")
        for series in [*self.actuals.values(), *self.forecasts.values()]:
            if [r.month for r in series] != list(range(1, MONTHS + 1)):
                raise ValueError("require 60 consecutive monthly closes")
        for series in self.forecasts.values():
            if any(r.issued != r.month - 1 for r in series):
                raise ValueError("forecast must precede each close")
        return self


def evaluate(actual, pred):
    # Fit a robust additive correction on years 1–3 only. Year 4 sets uncertainty.
    offsets = {}
    radius = {}
    for field in FIELDS:
        errors = [
            getattr(a, field) - getattr(p, field)
            for a, p in zip(actual[:CUT], pred[:CUT], strict=True)
        ]
        offsets[field] = round(median(errors[:36]))
        radius[field] = sorted(abs(e - offsets[field]) for e in errors[36:])[10]
    months = []
    scores = {}
    for i in range(CUT, MONTHS):
        row = {"month": i + 1, "fields": {}}
        for field in FIELDS:
            raw = getattr(pred[i], field)
            y = raw + offsets[field]
            signed = field in ("profit", "cash")
            if not signed:
                y = max(0, y)
            lo = y - radius[field]
            row["fields"][field] = {
                "raw": raw,
                "corrected": y,
                "low": lo if signed else max(0, lo),
                "high": y + radius[field],
                "seasonal": getattr(actual[i - 12], field),
            }
        months.append(row)
    for field in FIELDS:
        points = [
            (row["fields"][field], getattr(actual[row["month"] - 1], field))
            for row in months
        ]
        mae = {
            k: mean(abs(p[k] - y) for p, y in points)
            for k in ("corrected", "raw", "seasonal")
        }
        scores[field] = {
            "mae": mae,
            "bias": mean(p["corrected"] - y for p, y in points),
            "covered": sum(p["low"] <= y <= p["high"] for p, y in points),
            "mean_width": mean(p["high"] - p["low"] for p, y in points),
            "better_than_both": mae["corrected"] < min(mae["raw"], mae["seasonal"]),
        }
    return {"fit_through": CUT, "offsets": offsets, "months": months, "scores": scores}


def backtest(history: History):
    history = History.model_validate(history.model_dump())
    return {
        "input_digest": digest(history.model_dump()),
        "source": history.source,
        "companies": {
            k: evaluate(a, history.forecasts[k]) for k, a in history.actuals.items()
        },
        "release": False,
        "empirically_validated": False,
    }


def example():
    # Independent synthetic paths. No archived forecast sees a realized close.
    realized = Portfolio(Recipe(portfolio="all", conditions="executive", seed=910))
    projected = Portfolio(Recipe(portfolio="all", conditions="executive", seed=711))
    actual = {k: [] for k in realized.firms}
    forecasts = {k: [] for k in realized.firms}
    for i in range(MONTHS):
        for world, series in [(projected, forecasts), (realized, actual)]:
            for k, row in world.advance(Decision())["companies"].items():
                entry = {field: row[field] for field in FIELDS}
                series[k].append(
                    {
                        "month": i + 1,
                        **entry,
                        **({"issued": i} if world is projected else {}),
                    }
                )
    return History(source="synthetic", actuals=actual, forecasts=forecasts)
