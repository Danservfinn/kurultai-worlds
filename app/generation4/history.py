"""Chronological receipt replay. No connector or implicit access to live data."""

from __future__ import annotations

from statistics import mean

from pydantic import Field, model_validator

from .forecast import compare_patch, fit
from .schema import Strict, digest


class Observation(Strict):
    # Monthly index from a single business series, in its declared unit.
    period: int = Field(ge=1, le=2400)
    recorded: int = Field(ge=1, le=3000)
    value: int = Field(ge=-(10**13), le=10**13)
    revision: int = Field(ge=1)
    changed: bool = False

    @model_validator(mode="after")
    def order(self):
        if self.period > self.recorded:
            raise ValueError("premature receipt")
        return self


def as_of(records, when):
    winners = {}
    for r in records:
        if r.recorded > when:
            continue
        old = winners.get(r.period)
        if old and old.revision == r.revision and old != r:
            raise ValueError("disputed revision")
        if old is None or old.revision < r.revision:
            winners[r.period] = r
    return winners


def historical(records, when, *, horizon=1, method="smooth", start=3):
    if not 1 <= horizon <= 36 or not 3 <= start <= when <= 3000:
        raise ValueError("bad period")
    settled = as_of(records, when)
    rows = []
    for cutoff in range(start, when + 1):
        known = as_of(records, cutoff)
        past = [known.get(i) for i in range(1, cutoff + 1)]
        due = cutoff + horizon
        row = {
            "issued": cutoff,
            "due": due,
            "inputs": digest([x.model_dump() if x else None for x in past]),
        }
        if any(x is None or x.changed for x in past[-min(cutoff, 12) :]):
            row.update(status="abstained")
        else:
            xs = [x.value for x in past[-12:]]
            y = fit(xs, method)
            row.update(point=y, baseline=fit(xs, "last"))
            if due > when:
                row["status"] = "pending"
            elif due not in settled:
                row["status"] = "unresolved"
            elif settled[due].changed:
                row["status"] = "different exposure"
            else:
                fact = settled[due]
                row.update(
                    status="graded",
                    actual=fact.value,
                    revision=fact.revision,
                    error=abs(fact.value - y),
                    gain=abs(fact.value - row["baseline"]) - abs(fact.value - y),
                )
        rows.append(row)
    measured = [x for x in rows if x["status"] == "graded"]
    drift = len(measured) >= 3 and all(x["gain"] < 0 for x in measured[-3:])
    return {
        "rows": rows,
        "eligible": len(rows),
        "graded": len(measured),
        "suspend": drift,
        "mae": mean(x["error"] for x in measured) if measured else None,
    }


def shadow(series):
    """Chronological model challenge. Lock a single challenger on an earlier prefix."""
    if len(series) < 12:
        return {"status": "insufficient", "installed": False}
    cutoff = max(6, len(series) * 2 // 3)
    cutoff = min(cutoff, len(series) - 6)

    def loss(m):
        return sum(abs(fit(series[:i], m) - series[i]) for i in range(3, cutoff))

    challenger = min(["smooth", "seasonal"], key=loss)
    result = compare_patch(series, "last", challenger, cutoff)
    return dict(
        status="review" if result["review"] else "retain",
        method=challenger,
        cutoff=cutoff,
        **result,
    )
