"""Compile a crossed study to JSON. This entry point cannot execute an adapter."""

import argparse
import json
from pathlib import Path

from app.generation4.schema import Spec, digest

from .campaign import save
from .experiments import baselines, crossover, memory_grid
from .protocol import Candidate, Limits
from .trial import require


def prepare(data):
    candidate = Candidate.model_validate(data["parent"])
    require(candidate.track == "native", "native parent required")
    batches = [("baselines", [candidate, *baselines(candidate)])]
    shares = data.get("shares", [10, 30, 50, 80])
    require(len(set(shares)) == len(shares) > 0, "duplicate memory budget")
    for share, arms in zip(shares, memory_grid(candidate, shares), strict=True):
        batches.append((f"memory-{share}", arms))
    recipes = [Spec.model_validate(x) for x in data["companies"]]
    limits = Limits.model_validate(data["limits"])
    tiers = [(item["model"], item["effort"]) for item in data["tiers"]]
    require(len(set(tiers)) == len(tiers) >= 2, "distinct model tiers required")
    result = {}
    for label, batch in batches:
        for i, plan in enumerate(
            crossover(
                batch,
                recipes,
                data["seeds"],
                tiers,
                limits,
                repeats=data["repeats"],
                variants=data["variants"],
                threshold_cents=data["minimum_gain_cents"],
            )
        ):
            result[f"{label}-{i}"] = plan
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    plans = prepare(json.loads(args.design.read_bytes()))
    args.output.mkdir(exist_ok=False, mode=0o700)
    index = {"approved": False, "plans": {}, "worst_calls": 0}
    for label, plan in plans.items():
        save(args.output / (label + ".json"), plan)
        index["plans"][label] = digest(plan)
        index["worst_calls"] += plan["worst_calls"]
    save(args.output / "index.json", index)


if __name__ == "__main__":
    main()
