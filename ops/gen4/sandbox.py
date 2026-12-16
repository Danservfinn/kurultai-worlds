"""Optional native/offline JSONL agent container. No mounts, network, provider secrets or image pulls.
The image supplies a trusted adapter and local model. Self-reported usage is diagnostic only.
"""

from __future__ import annotations

import json
import os
import select
import subprocess
import time
import uuid

from app.generation4.schema import digest

from .trial import require


def argv(candidate, limits, name):
    return [
        "docker",
        "run",
        "--name",
        name,
        "--rm",
        "--pull=never",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user=65534:65534",
        "--pids-limit=128",
        "--tmpfs",
        "/tmp:rw,nosuid,size=192m",
        "--memory",
        str(limits["memory_mb"]) + "m",
        "--cpus",
        str(limits["cores"]),
        "-e",
        "HOME=/tmp",
        "-i",
        "sha256:" + candidate["build"],
    ]


class Offline:
    def __init__(self, plan):
        self.plan = plan
        self.process = None
        self.session = None
        self.approved = False

    def close(self):
        if self.process is not None:
            self.process.stdin.close()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                subprocess.run(
                    ["docker", "stop", "--time", "1", self.name],
                    check=False,
                    capture_output=True,
                    timeout=15,
                )
                self.process.wait(timeout=8)
            self.process.stdout.close()
            self.process = None

    def exchange(self, req, timeout):
        require(req["plan"] == digest(self.plan), "substitution")
        if req["op"] == "reserve":
            require(
                not self.approved and self.plan["track"] != "controlled", "bad scope"
            )
            self.approved = True
            self.left = req["max_calls"]
            return {"approved": req["plan"], "max_calls": self.left, "isolated": True}
        require(self.approved and self.left > 0, "closed")
        candidate = req["candidate"]
        require(digest(candidate) in self.plan["arms"], "candidate substituted")
        if req["session"] != self.session:
            self.close()
            self.session = req["session"]
            self.name = "kbo-g4-" + uuid.uuid4().hex
            self.process = subprocess.Popen(
                argv(candidate, self.plan["limits"], self.name),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                bufsize=0,
            )
        proc = self.process
        data = memoryview(
            json.dumps({"configuration": candidate, "frame": req["frame"]}).encode()
            + b"\n"
        )
        os.set_blocking(proc.stdin.fileno(), False)
        deadline = time.monotonic() + timeout
        reply = bytearray()
        while True:
            rd, wr, _ = select.select(
                [proc.stdout],
                [proc.stdin] if data else [],
                [],
                max(0, deadline - time.monotonic()),
            )
            if not rd and not wr:
                raise TimeoutError
            if wr:
                data = data[os.write(proc.stdin.fileno(), data) :]
            if rd:
                chunk = os.read(proc.stdout.fileno(), 65536)
                require(
                    bool(chunk) and len(reply) + len(chunk) <= 1048576, "adapter stream"
                )
                reply.extend(chunk)
                if b"\n" in chunk:
                    break
        require(
            not data and reply.count(b"\n") == 1 and reply[-1:] == b"\n",
            "unexpected frame",
        )
        obj = json.loads(reply)
        count = obj["usage"]["calls"]
        require(
            type(count) == int
            and 0 < count <= min(self.left, req["frame"]["remaining"]["calls"]),
            "excess usage",
        )
        self.left -= count
        return obj
