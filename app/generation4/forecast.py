"""Time-ordered forecasts. Scores in the input unit. No future observations passed to a predictor."""

from statistics import mean

from .schema import digest

HORIZONS = (7, 30, 90, 365, 1095)
METRICS = ("profit", "cash", "revenue", "minutes", "units")


def fit(xs, method):
    if method == "last":
        return xs[-1]
    if method == "seasonal":
        return xs[-12] if len(xs) >= 12 else xs[-1]
    if method == "smooth":
        return round(mean(xs[-3:]))
    raise ValueError("unknown forecast")


def calibration(xs):
    if len(xs) < 6:
        return {"status": "insufficient", "required": 6}
    # Prequential champion vs seasonal baseline. Select on strictly earlier errors.
    rows = []
    losses = {m: [] for m in ("last", "smooth", "seasonal")}
    for cutoff in range(3, len(xs)):
        seen = xs[:cutoff]
        methods = {m: fit(seen, m) for m in losses}
        choice = min(losses, key=lambda m: sum(losses[m]))
        predicted = methods[choice]
        target = xs[cutoff]
        rows.append(
            {
                "cutoff": cutoff,
                "inputs": digest(seen),
                "method": choice,
                "predicted": predicted,
                "actual": target,
                "error": abs(target - predicted),
            }
        )
        for m, y in methods.items():
            losses[m].append(abs(y - target))
    selected = min(losses, key=lambda m: sum(losses[m]))
    return {
        "status": "synthetic",
        "folds": rows,
        "next": fit(xs, selected),
        "method": selected,
        "mae": round(mean(r["error"] for r in rows), 2),
        "baseline_mae": round(mean(losses["seasonal"]), 2),
    }


def predict(days, defaults):
    # Weekly blocks with a local trend, plus historical residual spread.
    out = []
    for h in HORIZONS:
        for key in METRICS:
            series = [x[key] for x in days[-84:]]
            if not series:
                out.append({"horizon": h, "metric": key, "abstain": "no completed day"})
                continue
            if key == "cash":
                levels = series
                series = [y - x for x, y in zip([defaults] + levels[:-1], levels)]
            blocks = [sum(series[i : i + 7]) / 7 for i in range(0, len(series) - 6, 7)]
            center = mean(blocks[-4:]) if blocks else mean(series)
            point = round(center * h) + (levels[-1] if key == "cash" else 0)
            spread = round(
                max([abs(b - center) for b in blocks] + [abs(center) * 0.05]) * h
            )
            out.append(
                {
                    "horizon": h,
                    "metric": key,
                    "point": point,
                    "low": point - spread,
                    "high": point + spread,
                }
            )
    return out


def score_forecasts(vintages, days):
    out = []
    for cutoff, predictions in vintages:
        for q in predictions:
            h = q["horizon"]
            row = dict(cutoff=cutoff, **q)
            if "abstain" in q:
                row.update(status="abstained")
            elif cutoff + h > len(days):
                row.update(status="pending")
            else:
                k = q["metric"]
                target = days[cutoff : cutoff + h]
                actual = target[-1][k] if k == "cash" else sum(d[k] for d in target)
                prior = days[max(0, cutoff - h) : cutoff]
                baseline = (
                    (
                        prior[-1][k]
                        if k == "cash"
                        else round(mean(d[k] for d in prior) * h)
                    )
                    if prior
                    else None
                )
                # Proper interval score for central 80% bands. No assumption of achieved coverage.
                lo, hi = q["low"], q["high"]
                row.update(
                    status="observed",
                    actual=actual,
                    error=abs(actual - q["point"]),
                    covered=lo <= actual <= hi,
                    interval_score=hi - lo + 10 * max(lo - actual, actual - hi, 0),
                    baseline_error=abs(actual - baseline) if prior else None,
                )
            out.append(row)
    return out


def compare_patch(history, baseline, proposal, cutoff):
    """Candidate forecasters select a bounded method. Locked, later folds are examiner-owned."""
    if cutoff < 6 or len(history) - cutoff < 6:
        raise ValueError("need six development and six held-out periods")
    if baseline == proposal:
        raise ValueError("duplicate")

    def errors(m):
        return [
            abs(fit(history[:k], m) - history[k]) for k in range(cutoff, len(history))
        ]

    a, b = errors(baseline), errors(proposal)
    return {
        "commit": digest([history[:cutoff], baseline, proposal]),
        "evidence": digest(history),
        "current_mae": mean(a),
        "proposal_mae": mean(b),
        "review": mean(b) < 0.9 * mean(a) and max(b) <= max(a),
        "installed": False,
    }
