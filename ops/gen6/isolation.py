"""Probe the reference client twice with isolated, disposable fixture state."""

import json
import subprocess
import sys

from app.generation6.core import need
from app.generation6.world import Recipe, run

from .runtime import Bridge, Cell


def docker(*args):
    return subprocess.check_output(["docker", *args], timeout=15, text=True).strip()


def probe(image):
    results = []
    for _ in range(2):
        cell = Cell(image)
        try:
            bridge = Bridge(cell.exchange)
            bridge.turn({"id": "start", "time": 0})
            config = json.loads(docker("inspect", cell.name))[0]
            host = config["HostConfig"]
            need(
                config["Image"] == "sha256:" + image
                and config["Config"]["User"] == "65534:65534"
                and host["NetworkMode"] == "none"
                and host["ReadonlyRootfs"]
                and not host["Privileged"]
                and not host["Binds"]
                and not config["Mounts"]
                and host["Memory"] == 512 * 1024**2
                and host["PidsLimit"] == 128
                and "ALL" in host["CapDrop"]
                and "no-new-privileges" in host["SecurityOpt"],
                "unsafe cell",
            )
            docker(
                "exec",
                cell.name,
                "python",
                "-I",
                "-c",
                "from pathlib import Path; p=Path('/tmp/g6-private'); assert not p.exists(); p.write_text('fixture')",
            )
            result = run(Recipe(months=1), bridge, replay=True)
            results.append(
                {
                    "head": result["head"],
                    "messages": len(bridge.trace),
                    "completed": result["stats"]["done"],
                }
            )
        finally:
            cell.close()
    need(results[0] == results[1], "nonrepeatable container")
    return {"image": image, "cells": results, "dispatch": False}


if __name__ == "__main__":
    print(json.dumps(probe(sys.argv[1])))
