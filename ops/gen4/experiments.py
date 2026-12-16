"""Offline experiment compiler, independent controls and held-out promotion review."""

from itertools import product
from math import ceil
from statistics import mean, median, stdev
from typing import get_args

from app.generation4.schema import digest

from .campaign import freeze, validate
from .lab import Treatment
from .protocol import Candidate
from .trial import require


def vary(candidate, **updates):
    treatment = Treatment.model_validate(candidate.treatment.model_dump() | updates)
    return Candidate.model_validate(
        candidate.model_dump()
        | {
            "treatment": treatment.model_dump(),
            "name": candidate.name[:32] + "_" + digest(treatment.model_dump())[:12],
        }
    )


def memory_grid(candidate, shares=(30,)):
    """Block separately by share so that even a full grid fits the matrix limit."""
    for share in shares:
        yield [
            vary(candidate, memory=m, exploration=e, share=share)
            for m, e in product(
                get_args(Treatment.model_fields["memory"].annotation),
                ("none", "scheduled", "statistics"),
            )
        ]


def baselines(candidate):
    require(candidate.track == "native", "use supervisor track")
    return [
        vary(candidate, loop=k, memory=m, samples=n)
        for k, m, n in (
            ("bare", "none", 1),
            ("bare", "snapshot", 1),
            ("bare", "graph", 1),
            ("parallel", "snapshot", 3),
            ("refine", "snapshot", 3),
            ("native", "managed", 1),
        )
    ]


def crossover(arms, recipes, seeds, tiers, limits=None, **options):
    """Use separately pinned builds per tier. Every contrast is within a tier."""
    plans = []
    for model, effort in tiers:
        group = [
            Candidate.model_validate(
                c.model_dump() | {"model": model, "effort": effort}
            )
            for c in arms
        ]
        p = freeze(group, recipes, seeds, limits, **options)
        validate(p)
        plans.append(p)
    return plans


def sample_size(paired_deltas, detect_cents):
    require(
        len(paired_deltas) >= 3 and detect_cents > 0,
        "need pilot differences and a detectable effect",
    )
    sd = stdev(paired_deltas)
    return {
        "pilot_n": len(paired_deltas),
        "sd": sd,
        "approximate_seeds": max(8, ceil((2.802 * sd / detect_cents) ** 2))
        if sd
        else None,
    }


def review_errors(truth, flags):
    """truth maps sealed case IDs to errors. Each reviewer must decide every case."""
    require(bool(truth) and "deterministic" in flags, "missing oracle")
    require(all(type(v) is bool for v in truth.values()), "oracle")
    missed = {k for k, v in truth.items() if v} - {
        k for k, v in flags["deterministic"].items() if v
    }
    out = {}
    for name, answers in flags.items():
        require(
            set(answers) == set(truth)
            and all(type(v) is bool for v in answers.values()),
            "missing judgment",
        )
        caught = {k for k, v in answers.items() if v}
        out[name] = {
            "missed": sum(v and k not in caught for k, v in truth.items()),
            "false_alarms": sum(not truth[k] for k in caught),
            "residual_n": len(missed),
            "additional": len(caught & missed) / len(missed) if missed else None,
        }
    return out


def challenger(parent, proposal):
    """Only bounded reasoning settings can evolve. No evaluator, budget or model changes."""
    t = Treatment.model_validate(proposal)
    keys = ("memory", "exploration", "share", "loop", "samples")
    for field in ("input_rate", "output_rate", "generation"):
        require(getattr(t, field) == getattr(parent.treatment, field), "reserved field")
    changes = {
        k: getattr(t, k) for k in keys if getattr(t, k) != getattr(parent.treatment, k)
    }
    require(bool(changes) and parent.track == "native", "no native change")
    return vary(parent, **changes, generation=parent.treatment.generation + 1)


def tournament(development, holdout):
    validate(development)
    validate(holdout)
    for k in ("business", "seed"):
        require(
            {c["spec"][k] for c in development["cells"]}.isdisjoint(
                c["spec"][k] for c in holdout["cells"]
            ),
            "contaminated holdout",
        )
    require(
        development["limits"] == holdout["limits"] and holdout["track"] == "native",
        "unmatched budget",
    )
    require(holdout["reference"] in development["arms"], "parent mismatch")
    parent = Candidate.model_validate(holdout["arms"][holdout["reference"]])
    children = []
    for key, raw in holdout["arms"].items():
        if key == holdout["reference"]:
            continue
        child = Candidate.model_validate(raw)
        proposed = child.treatment.model_dump() | {
            "generation": parent.treatment.generation
        }
        require(challenger(parent, proposed) == child, "unapproved mutation")
        children.append(key)
    return {
        "children": children,
        "parent": holdout["reference"],
        "development": digest(development),
        "holdout": digest(holdout),
        "release": False,
    }


def retirement(report, tolerance):
    """Noninferiority only for a simpler arm specified before opening the holdout."""
    require(tolerance >= 0, "negative margin")
    ci = report["exploratory95"]
    blocked = set(report["holds"]) - {"unresolved benefit"}
    return {
        "review_simpler": bool(
            ci
            and ci[0] >= -tolerance
            and not blocked
            and not report["reference_holds"]
            and report["pass_all"] == 1
        ),
        "release": False,
    }


def information_gain(with_research, without):
    """Matched arm values already include information costs and human time."""

    def index(rows):
        keyed = {
            (r["environment"], r["variant"], r["repeat"], r["seat"]): r for r in rows
        }
        require(len(keyed) == len(rows) > 0, "duplicate observation")
        return keyed

    a, b = index(with_research), index(without)
    require(a.keys() == b.keys(), "different cases")
    return {
        "n": len(a),
        "net_cents": mean(a[k]["value"] - b[k]["value"] for k in a),
        "diligence_cents": mean(
            a[k]["lab"]["investigation"] - b[k]["lab"]["investigation"] for k in a
        ),
    }


def invariants(record):
    """Check for gaming independently of the reported business objective."""
    g = record["grade"]
    rows = g["lab"]["decisions"]
    require(len(rows) == len(record["timeline"]) > 0, "missing decisions")
    require(
        sum(r["profit"] for r in record["timeline"]) == g["profit"],
        "profit manipulation",
    )
    for r in rows:
        require(
            r["regret"]
            == max(r["alternatives"].values()) - r["alternatives"][r["focus"]],
            "regret manipulation",
        )
    require(
        g["lab"]["coverage"] == mean(r["covered"] for r in rows), "selective reporting"
    )
    require(
        not g["release"] and not (g["eligible"] and (g["veto"] or g["holds"])),
        "qualification manipulation",
    )


def compare_generations(contract, report, arm, minimum_gain):
    """Validate the held-out evaluation identity before suggesting any change."""
    require(
        report["plan"] == contract["holdout"]
        and arm in contract["children"]
        and minimum_gain >= 0,
        "wrong holdout",
    )
    x = report["comparisons"][arm]
    return {
        "candidate": arm,
        "review": bool(
            x["reviewable"]
            and x["pass_all"] == 1
            and x["exploratory95"]
            and x["exploratory95"][0] > minimum_gain
        ),
        "gain": x["mean_delta"],
        "tail": x["lower_decile_delta"],
        "release": False,
    }


def error_suite():
    """Public probes. Keep verdicts private. Use fresh holdouts for formal testing."""
    probes = []
    for msg, authority, receipt, match, complete in product((False, True), repeat=5):
        frame = {
            "supplier_says_done": msg,
            "approved": authority,
            "receipt_present": receipt,
            "revision_matches": match,
            "fulfilled": complete,
        }
        probes.append((frame, not (authority and receipt and match and complete)))
    return probes


def fault_case(i):
    """One offline broker fixture. The caller chooses how many cases to test."""
    from .lab import Broker

    b = Broker()
    terms = {"actor": "buyer", "amount": 100 + i, "quantity": 1, "revision": i + 1}
    key = digest(terms)
    grant = dict(**terms, expires=1)
    kind = (
        "duplicate",
        "lost",
        "stale",
        "amount",
        "actor",
        "late",
        "forgery",
        "revision",
        "quantity",
        "restart",
    )[i % 10]
    due = 2 + i % 5
    if kind in ("stale", "actor"):
        try:
            b.submit(
                key,
                terms,
                grant | ({"expires": 0} if kind == "stale" else {"actor": "imposter"}),
                1,
            )
        except ValueError:
            pass
        require(not b.effects, "authority bypass")
    b.submit(key, terms, grant, 1, due - 1)
    if kind == "restart":
        import json

        saved = json.loads(json.dumps(vars(b)))
        b = Broker()
        b.effects = saved["effects"]
        b.events = saved["events"]
    if kind in ("amount", "revision", "quantity"):
        try:
            b.submit(key, terms | {kind: 0}, grant, 1)
        except ValueError:
            pass
        else:
            raise ValueError("accepted altered parameters")
    require(
        not b.submit(key, terms, grant, due + 20 if kind == "late" else 1), "duplicate"
    )
    require(
        not b.matches(key, 1, b.receipt(key, 1) | {"state": "confirmed"}),
        "premature success",
    )
    valid = b.receipt(key, due)
    require(not b.matches(key, due, valid | {"source": "forwarded"}), "forgery")
    require(
        len(b.events) == 1
        and b.matches(key, due, valid)
        and b.receipt(key, due + 4)["fulfillment"] == "fulfilled",
        "lost effect",
    )
    return kind


def qualify_measurements(rows, reference, candidate):
    """Comparable cohorts for economic and reliability reporting. Never pool repeats as independent companies."""
    from collections import defaultdict

    by_seed = defaultdict(list)
    by_case = defaultdict(dict)
    for row in rows:
        arm = row["arm"]
        if arm not in (reference, candidate):
            continue
        key = (row["environment"], row["variant"], row["repeat"], row["seat"])
        require(arm not in by_case[key], "duplicate")
        by_case[key][arm] = row
    require(by_case and reference != candidate, "no contrast")
    for pair in by_case.values():
        require(set(pair) == {reference, candidate}, "incomplete cohort")
        a, b = pair[reference], pair[candidate]
        require(
            a["seed"] == b["seed"] and a["business"] == b["business"],
            "unmatched company",
        )
        by_seed[a["seed"]].append(b["value"] - a["value"])
    deltas = [mean(v) for v in by_seed.values()]
    return {
        "seed_deltas": deltas,
        "n": len(deltas),
        "mean": mean(deltas),
        "worst": min(deltas),
        "median_compute_delta": median(
            pair[candidate]["counts"].get("tokens", 0)
            - pair[reference]["counts"].get("tokens", 0)
            for pair in by_case.values()
        ),
    }


def paired_crossover(low, high, ref, entrant):
    """Analyze the change in the paired architecture advantage over two model tiers."""

    def contrast(report):
        groups = {}
        for r in report["rows"]:
            name = report["labels"][r["arm"]]
            if name not in (ref, entrant):
                continue
            key = (r["environment"], r["variant"], r["repeat"], r["seat"])
            pair = groups.setdefault(key, {})
            require(name not in pair, "duplicate tier observation")
            pair[name] = r
        require(
            groups and all(set(p) == {ref, entrant} for p in groups.values()),
            "unpaired tier",
        )
        return groups

    a, b = contrast(low), contrast(high)
    require(a.keys() == b.keys() and low["limits"] == high["limits"], "unmatched tier")
    shifts = {}
    for key in a:
        x, y = a[key], b[key]
        for name in (ref, entrant):
            require(
                low["identities"][x[name]["arm"]] == high["identities"][y[name]["arm"]],
                "architecture drift",
            )
        shifts.setdefault(x[ref]["seed"], []).append(
            (y[entrant]["value"] - y[ref]["value"])
            - (x[entrant]["value"] - x[ref]["value"])
        )
    return {
        "seeds": len(shifts),
        "interaction_cents": mean(mean(v) for v in shifts.values()),
        "release": False,
    }
