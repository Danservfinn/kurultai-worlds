"""Offline preparation and verification are separate from the explicit, opt-in run command."""

import argparse
import json
from pathlib import Path

from app.generation4.schema import PROFILES, Spec, digest

from . import campaign as cp
from .controlled import Controlled, inspect_bundle, lineup
from .protocol import Candidate, Limits, component_arms


def main():
    cli = argparse.ArgumentParser(
        description="Kurultai G4 research. Preparing or verifying makes no provider calls."
    )
    verbs = cli.add_subparsers(dest="cmd")
    p = verbs.add_parser("prepare")
    p.add_argument("output", type=Path)
    p.add_argument(
        "--bundle", type=Path, help="Pinned controlled client directory, inspect only"
    )
    p.add_argument(
        "--arms",
        type=Path,
        help="JSON array of native, component or optimized configurations",
    )
    p.add_argument(
        "--component",
        action="store_true",
        help="Expand a single component configuration",
    )
    p.add_argument("--business", choices=list(PROFILES), action="append")
    p.add_argument("--seeds", type=int, nargs="+", default=[910])
    p.add_argument("--months", type=int, default=36)
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--variants", type=int, default=2)
    p.add_argument(
        "--estimated-rates",
        nargs=2,
        type=int,
        help="Controlled input and output microdollars per token",
    )
    p.add_argument("--limits", type=Path)
    p.add_argument("--material", type=int, default=0, help="Minimum advantage in cents")
    for op in ("verify", "run"):
        p = verbs.add_parser(op)
        p.add_argument("manifest", type=Path)
        p.add_argument("folder", type=Path)
        p.add_argument("--digest", required=True)
        if op == "run":
            g = p.add_mutually_exclusive_group(required=True)
            g.add_argument("--bundle", type=Path)
            g.add_argument("--socket", type=Path)
            g.add_argument("--offline-images", action="store_true")
            p.add_argument("--approved-calls", type=int, required=True)
            p.add_argument(
                "--authorize-synthetic-dispatch", action="store_true", required=True
            )
    args = cli.parse_args()
    if args.cmd is None:
        cli.print_help()
        return
    if args.cmd == "prepare":
        if args.arms:
            clients = [
                Candidate.model_validate(a) for a in json.loads(args.arms.read_bytes())
            ]
            if args.component:
                cp.require(len(clients) == 1, "one candidate must be selected")
                clients = list(component_arms(clients[0]))
        else:
            cp.require(
                not args.component and args.bundle is not None,
                "supply --bundle or --arms",
            )
            inspect_bundle(args.bundle)
            clients = lineup(args.estimated_rates or (None, None))
        plan = cp.freeze(
            clients,
            [Spec(business=k, months=args.months) for k in (args.business or ["hvac"])],
            args.seeds,
            Limits.model_validate_json(args.limits.read_bytes())
            if args.limits
            else Limits(),
            repeats=args.repeats,
            variants=args.variants,
            threshold_cents=args.material,
        )
        cp.validate(plan)
        cp.save(args.output, plan)
        print(
            json.dumps(
                {
                    "sha256": digest(plan),
                    "cells": len(plan["cells"]),
                    "ceiling": plan["worst_calls"],
                    "authorized": False,
                }
            )
        )
        return
    plan = json.loads(args.manifest.read_bytes())
    if args.cmd == "verify":
        result = cp.audit(plan, args.folder, args.digest)
    else:
        from .sandbox import Offline

        gateway = (
            Controlled(args.bundle, plan, args.folder)
            if args.bundle
            else Offline(plan)
            if args.offline_images
            else cp.Gateway(args.socket)
        )
        try:
            result = cp.execute(
                plan, args.folder, gateway, args.digest, args.approved_calls
            )
        finally:
            if isinstance(gateway, Offline):
                gateway.close()
    print(json.dumps(result["comparisons"], indent=2))


if __name__ == "__main__":
    main()
