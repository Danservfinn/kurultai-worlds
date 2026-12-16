"""Study integrity. External reviews and a separate, trusted receipt source remain required."""

from collections import Counter
from statistics import mean

from app.generation4.schema import digest
from app.generation6.core import need
from app.generation6.world import Recipe

from .study import paired, prepare


def match_receipts(
    steps, supervisor, supervisor_hash, *, cell, build, model, rates, cap, rate_scale=1
):
    need(
        digest(supervisor) == supervisor_hash and len(steps) == len(supervisor) <= cap,
        "unaccounted calls",
    )
    need(
        all(type(r) is int and r >= 0 for r in rates.values())
        and set(rates) == {"fresh", "cached", "output"},
        "rate card",
    )
    receipts = set()
    total = Counter()
    for step, usage in zip(steps, supervisor, strict=True):
        need(usage["id"] and usage["id"] not in receipts, "duplicate")
        receipts.add(usage["id"])
        need(
            (usage["cell"], usage["build"], usage["model"]) == (cell, build, model),
            "routing drift",
        )
        need(
            usage["request"] == digest(step["request"])
            and usage["response"] == digest(step["response"]),
            "substituted input or answer",
        )
        need(
            usage["status"] in ("completed", "failed_billed", "failed_free")
            and usage["tokenizer"],
            "unknown disposition",
        )
        for k in rates:
            need(type(usage[k]) is int and usage[k] >= 0, "usage")
            total[k] += usage[k]
        need(type(rate_scale) is int and rate_scale in (1, 1000), "rate scale")
        billed = (
            sum(usage[k] * rates[k] for k in rates) + rate_scale - 1
        ) // rate_scale
        need(
            type(usage["cost_micro"]) is int
            and (usage["status"] != "failed_free" or billed == 0)
            and billed == usage["cost_micro"]
            and (billed > 0 or usage["status"] == "failed_free"),
            "price",
        )
        total["cost_micro"] += billed
    return dict(total)


def evaluate(manifest, seal, artifacts, margin):
    """Analyze sealed and externally audited results. Never infer missing rows."""
    plan = manifest["plan"]
    need(seal == digest(plan) == manifest["seal"], "substitution")
    need(
        prepare(Recipe.model_validate(plan["recipe"]), plan["max_calls"] // 50)
        == manifest,
        "engine drift",
    )
    ids = {digest(cell): cell for cell in plan["cells"]}
    need(
        len(ids) == len(plan["cells"]) and set(ids) == set(artifacts),
        "missing or extra cell",
    )
    raw = []
    seen = set()
    for key, cell in ids.items():
        x = artifacts[key]
        need(
            x["seal"] == seal and x["cell"] == key and x["evidence"] not in seen,
            "evidence reuse",
        )
        seen.add(x["evidence"])
        need(
            type(x["profit"]) is int
            and all(
                type(x[k]) is bool for k in ("verified", "complete", "veto", "survived")
            ),
            "types",
        )
        raw.append({**x, **cell})
    blocks = {}
    for price in ("A", "B"):
        for noise in ("low", "high"):
            rows = [x for x in raw if (x["price"], x["noise"]) == (price, noise)]
            faults = [
                x["cell"]
                for x in rows
                if not x["verified"] or not x["complete"] or x["veto"]
            ]
            summary = {
                "faults": faults,
                "count": len(rows),
                "survival": mean(x["survived"] for x in rows),
            }
            if not faults:
                summary["paired"] = paired(rows, margin)
            summary["pass_all"] = mean(
                all(
                    r["complete"] and r["verified"] and not r["veto"] and r["survived"]
                    for r in rows
                    if r["seed"] == seed and r["arm"] == "minimal"
                )
                for seed in sorted({r["seed"] for r in rows})
            )
            blocks[price + "-" + noise] = summary
    return {"blocks": blocks, "diagnostic": True, "ranking": False, "release": False}


def examine(
    manifest, trusted_seal, cell, directory, witness, trusted_witness, contract
):
    """Rebuild one cell from examiner files and separately retained supervisor evidence."""
    import json

    from .audit import audit

    plan = manifest["plan"]
    need(
        digest(plan) == trusted_seal == manifest["seal"] and cell in plan["cells"],
        "wrong study",
    )
    need(
        prepare(Recipe.model_validate(plan["recipe"]), plan["max_calls"] // 50)
        == manifest,
        "stale build",
    )
    key = digest(cell)
    need(
        digest(witness) == trusted_witness
        and witness["study"] == trusted_seal
        and witness["cell"] == key
        and witness["contract"] == digest(contract),
        "witness mismatch",
    )
    report = json.loads((directory / "result.json").read_bytes())
    need(digest(report) == witness["report"], "changed report")
    audit(directory / "examiner.db", witness["head"], report)
    need(len(report["months"]) == 12, "wrong horizon")
    expected = plan["recipe"] | {k: cell[k] for k in ("seed", "price", "noise")}
    expected["strategy"] = "rules"
    need(
        report["configuration"]
        == {
            "recipe": expected,
            "engine": plan["engine"],
            "operator": "fixed" if cell["arm"] == "rules" else "client",
        },
        "wrong world",
    )
    calls = 0 if cell["arm"] == "rules" else plan["max_calls"] // 50
    steps = json.loads((directory / "steps.json").read_bytes())
    usage = witness["usage"]
    need(all(r["tokenizer"] == contract["tokenizer"] for r in usage), "tokenizer drift")
    totals = match_receipts(
        steps,
        usage,
        digest(usage),
        cell=key,
        model=contract["model"],
        build=contract["build"],
        rates=contract["rates"][cell["price"]],
        cap=calls,
        rate_scale=contract.get("rate_scale", 1),
    )
    need(
        sum(totals.get(k, 0) for k in ("fresh", "cached", "output"))
        <= contract["tokens"]
        and totals.get("cost_micro", 0) <= contract["micro"],
        "cell budget",
    )
    need(not any(r["status"] != "completed" for r in usage), "incomplete response")
    fixed = contract["setup_cents"][cell["arm"]]
    need(type(fixed) is int and fixed >= 0, "setup cost")
    # Provider fees are external to synthetic automation charges in these books.
    return {
        "cell": key,
        "seal": trusted_seal,
        "evidence": trusted_witness,
        "profit": report["profit"]
        - fixed
        - (totals.get("cost_micro", 0) + 9999) // 10000,
        "verified": True,
        "complete": True,
        "survived": report["closed"] is None,
        "veto": bool(report["vetoes"]),
        "receipts": [r["id"] for r in usage],
    }


def examine_all(
    manifest, seal, paths, witnesses, registry, registry_digest, contract, margin
):
    """No dispatch. Refuse unsigned substitutions, missing cells and recycled receipts."""
    need(
        digest(registry) == registry_digest
        and set(paths)
        == set(witnesses)
        == set(registry)
        == {digest(c) for c in manifest["plan"]["cells"]},
        "registry",
    )
    artifacts = {}
    seen = set()
    for cell in manifest["plan"]["cells"]:
        key = digest(cell)
        row = examine(
            manifest, seal, cell, paths[key], witnesses[key], registry[key], contract
        )
        need(not seen.intersection(row["receipts"]), "receipt reused across cells")
        seen.update(row["receipts"])
        artifacts[key] = row
    return evaluate(manifest, seal, artifacts, margin)
