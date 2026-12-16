"""One tool-free native turn per review. Only the supervisor can supply a model reply."""

import json, select, shutil, subprocess, tempfile, threading
from pathlib import Path
from adapters.legacy import bridge
from app.generation4.schema import digest
from app.generation6.core import need, pack
from app.generation6.world import Choice
from .oauth import MODEL

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "adapters"
NAMES = ("ClaudeCode", "Hermes", "Pi", "DeepSeek", "Paiza")


def node_turn(name, task, ask):
    script = BASE / ("pi.mjs" if name == "Pi" else "dist/deepseek-loop.mjs")
    policy = f"""(version 1)(allow default)(deny network*)(deny process-fork)
    (deny file-write*)(deny file-read* (subpath "/Users") (subpath "/Volumes") (subpath "/private"))
    (allow file-read-metadata)(allow file-read* (subpath "{BASE}"))"""
    with subprocess.Popen(
        ["/usr/bin/sandbox-exec", "-p", policy, shutil.which("node"), str(script)],
        cwd=BASE,
        env={"HOME": "/nonexistent", "PATH": "/usr/bin:/bin"},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as proc:

        def exchange(obj):
            proc.stdin.write((pack(obj) + "\n").encode())
            proc.stdin.flush()
            need(select.select([proc.stdout], [], [], 15)[0], "adapter watchdog")
            return json.loads(proc.stdout.readline(65536))

        try:
            packet = exchange(dict(task=task, model=MODEL))
            text, usage = ask(packet["messages"])
            result = exchange(
                dict(
                    text=text,
                    input=usage["prompt_tokens"],
                    output=usage["completion_tokens"],
                )
            )
            need(proc.wait(timeout=5) == 0 and not proc.stdout.read(1), "invalid exit")
            return result["decision"]
        finally:
            if proc.poll() is None:
                proc.kill()


def turn(name, frame, model, *, tools=False):
    need(name in NAMES[:-1], "unknown entrant")
    task = pack(frame)
    lock = threading.Lock()
    called = []

    def ask(messages):
        with lock:
            need(not called, "duplicate inference")
            called.append(None)
        need(
            messages[-1] == dict(role="user", content=task)
            and all(
                m["role"] == "system" and type(m["content"]) is str
                for m in messages[:-1]
            ),
            "frame drift",
        )
        if name == "Hermes":
            for m in messages[:-1]:
                m["content"] = (
                    m["content"].partition("Active Hermes profile:")[0].rstrip()
                )
        need(
            all(
                "/Users/" not in m["content"] and "/private/var/" not in m["content"]
                for m in messages
            ),
            "host metadata",
        )
        answer, usage = model(messages)
        if not (tools and set(answer) == {"brain"}):
            choice = Choice.model_validate(answer)
            need(choice.model_fields_set, "empty policy")
        called[0] = digest(answer)
        return pack(answer), usage

    if name in ("Pi", "DeepSeek"):
        result = node_turn(name, task, ask)
    else:
        with tempfile.TemporaryDirectory() as home:
            result, _ = bridge.invoke(
                name,
                bridge.paths(),
                Path(home).resolve(),
                "Return the requested synthetic policy as JSON only.",
                task,
                {},
                ask,
            )
    need(called == [digest(result)], "changed policy")
    return result
