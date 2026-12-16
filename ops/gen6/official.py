"""Autonomous and controlled tracks. No provider at import, preview or fixture time."""

import argparse, json, sqlite3, time, subprocess, tempfile, os, fcntl
from pathlib import Path
from contextlib import closing
from . import pilot, oauth
from app.services.simulation_brain import Brain, VERSION as BRAIN_VERSION
from .entrants import NAMES, ROOT, turn
from .audit import audit
from .runtime import Bridge, Cell
from .study import fingerprint
from .qualification import match_receipts
from app.generation4.schema import digest
from app.generation6.core import need, pack
from app.generation6.world import Recipe, run, Choice


class Incomplete(Exception):
    """Quarantine this world. Never fabricate a replacement action."""


class Ledger:
    def __init__(self, path, grant):
        self.path = path
        self.grant = grant
        with closing(sqlite3.connect(path)) as db, db:
            db.execute(
                "create table if not exists identity(id integer primary key, seal text)"
            )
            db.execute("insert or ignore into identity values(1,?)", (digest(grant),))
            need(
                db.execute("select seal from identity").fetchall()
                == [(digest(grant),)],
                "study drift",
            )
            db.execute("""create table if not exists attempts(id integer primary key, cell text, slot int, command text, started real,
                state text, provider text unique, body text, response text, receipt text)""")

    def call(self, key, slot, command, body, send):
        g = self.grant
        pin = digest([command, body])
        with closing(sqlite3.connect(self.path)) as db:
            with db:
                db.execute("begin immediate")
                old = db.execute(
                    "select command,state,response,receipt from attempts where cell=? and slot=? order by id",
                    (key, slot),
                ).fetchall()
                for stamp, state, data, receipt in old:
                    need(stamp == pin, "replay drift")
                    if state == "done":
                        r = json.loads(receipt)
                        result = json.loads(data)
                        need(
                            r["cell"] == key
                            and r["request"] == digest(body)
                            and r["response"] == digest(result)
                            and r["command"] == digest(command),
                            "receipt drift",
                        )
                        return result, r
                    if state != "connect":
                        raise Incomplete("unresolved reservation")
                count, last = db.execute(
                    "select count(*),max(started) from attempts"
                ).fetchone()
                if old:
                    spent = db.execute(
                        "select count(*) from (select 1 from attempts group by cell,slot)"
                    ).fetchone()[0]
                    if len(old) > 1 or count - spent >= g["spares"]:
                        raise Incomplete("no retry allowance")
                need(count < g["cap"] and 0 <= slot < g["reviews"], "cap")
                if last:
                    time.sleep(max(0, last + 60 / g["contract"]["rpm"] - time.time()))
                now = time.time()
                need(now + 60 < g["expires"], "expired")
                row = db.execute(
                    "insert into attempts(cell,slot,command,started,state,body) values(?,?,?,?,'pending',?)",
                    (key, slot, pin, now, pack(body)),
                ).lastrowid
            try:
                result, r = send()
            except oauth.ConnectionTimeout:
                with db:
                    db.execute("update attempts set state='connect' where id=?", (row,))
                if not old and g["spares"]:
                    return self.call(key, slot, command, body, send)
                raise Incomplete("connection timeout") from None
            except (TimeoutError, oauth.UncertainTimeout):
                raise Incomplete("ambiguous timeout") from None
            with db:
                db.execute(
                    "update attempts set state='done',provider=?,response=?,receipt=? where id=?",
                    (r["id"], pack(result), pack(r), row),
                )
            return result, r


class NativeCampaign:
    def __init__(self, g, cell, ledger, transport):
        self.g, self.cell, self.ledger, self.transport = g, cell, ledger, transport
        if cell["arm"] == "Paiza":
            self.g = g | {
                "contract": g["contract"] | dict(build=g["paiza_build"], paiza=True)
            }
        self.track = g.get("track", "autonomous")
        self.brain = Brain("hvac", (ROOT / "adapters/paiza62/owner.json").read_text())
        self.last_review = None
        self.steps = []
        self.usage = []

    def review_due(self, frame, kind):
        if self.track != "autonomous" or self.last_review is None:
            return False
        age = frame["time"] - self.last_review
        alert = (
            kind == "exception"
            or frame.get("flagged")
            or (self.brain.forecast() or 0) < 0
        )
        return bool(alert and age >= 7 * 1440)

    def infer(self, key, command, now):
        self.last_review = now
        results = []
        while True:
            left = self.g["reviews"] - len(self.steps)
            need(left > 0, "empty review budget")
            tools = self.track == "autonomous" and left > 1 and len(results) < 3
            packet = {
                "task": json.loads(command[-1]),
                "company_brain": self.brain.context(),
                "remaining_calls": left,
                "findings": results,
                "track": self.track,
            }
            receipt, answer = self._step(
                key, command, now + len(results), packet, tools
            )
            if set(answer) != {"brain"}:
                self.brain.observe(
                    "review",
                    {
                        "time": now,
                        "receipt": receipt["decision"],
                        "queries": len(results),
                    },
                )
                return receipt, answer
            need(tools, "brain tools unavailable")
            query = answer["brain"]
            try:
                result = self.brain.tool(query)
            except (KeyError, ValueError, TypeError):
                result = {"status": "invalid request"}
            results.append(dict(query=query, result=result))
            self.brain.observe(
                "query",
                {
                    "op": query.get("op") if type(query) == dict else None,
                    "result": digest(result),
                },
            )

    def _step(self, key, command, now, frame, tools):
        g = self.g
        c = g["contract"] | dict(brain_tools=tools)
        need(key == digest(self.cell) and self.transport is not None, "wrong cell")

        def model(messages):
            # Preserve the native system context as data under common policy instructions.
            prompt = pack(frame) if c.get("paiza") else pack(messages)
            wire = oauth.wire(pilot.official_payload(c, prompt))

            def send():
                with closing(sqlite3.connect(":memory:")) as scratch:
                    meter = pilot.Supervisor(
                        dict(g, contract=c, study={"plan": {"max_calls": 50}}),
                        self.cell,
                        scratch,
                        self.transport,
                    )
                    receipt, _ = meter.infer(key, [*command[:-1], prompt], now)
                    need(meter.steps[0]["request"] == wire, "wire drift")
                    receipt["command"] = digest(command)
                    return meter.steps[0]["response"], receipt

            data, r = self.ledger.call(key, len(self.steps), command, wire, send)
            self.steps.append(dict(request=wire, response=data))
            self.usage.append(r)
            (msg,) = [x for x in data["output"] if x["type"] == "message"]
            text = msg["content"][0]["text"]
            u = data["usage"]
            return json.loads(text), dict(
                prompt_tokens=u["input_tokens"],
                completion_tokens=u["output_tokens"],
                total_tokens=u["total_tokens"],
            )

        if c.get("paiza"):
            answer, _ = model(None)
        else:
            policy = turn(self.cell["arm"], frame, model, tools=tools)
            answer = (
                policy
                if set(policy) == {"brain"}
                else dict(decision=Choice.model_validate(policy).model_dump())
            )
        need(digest(answer) == self.usage[-1]["decision"], "decision drift")
        return self.usage[-1], answer

    def reconcile(self, key, usage, mult):
        c = self.g["contract"]
        need(usage and usage == self.usage, "unmatched receipts")
        total = match_receipts(
            self.steps,
            usage,
            digest(usage),
            cell=key,
            build=c["build"],
            model=c["model"],
            rates=c["rates"][self.cell["price"]],
            cap=self.g["reviews"],
            rate_scale=1000,
        )
        need(
            total["cost_micro"] <= c["micro"]
            and sum(total[k] for k in pilot.FIELDS) <= c["tokens"],
            "cell limit",
        )
        return total


def pins():
    import hashlib, shutil
    from adapters.legacy import bridge

    base = ROOT / "adapters"
    paths = bridge.paths()
    targets = [
        base / "package-lock.json",
        base / "package.json",
        base / "pi.mjs",
        base / "port.mjs",
        base / "dist/deepseek-loop.mjs",
        ROOT / "official-roster.json",
        ROOT / "app/services/simulation_brain.py",
        ROOT / "app/services/knowledge.py",
    ]
    targets.extend(
        p
        for p in [
            base / "legacy/bridge.py",
            base / "legacy/hermes_entry.py",
            *(base / "paiza62").rglob("*"),
        ]
        if p.is_file() and "__pycache__" not in p.parts
    )
    targets.extend(
        [
            Path(paths["claude"]),
            Path(paths["python"]).resolve(),
            Path(paths["hermes"]) / "run_agent.py",
            Path(shutil.which("node")).resolve(),
        ]
    )
    values = {}
    for p in targets:
        with p.open("rb") as f:
            values[str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else p.name] = (
                hashlib.file_digest(f, "sha256").hexdigest()
            )
    for name, path in [("Hermes", paths["hermes"]), ("DeepSeek", base / "deepseek")]:
        values[name] = subprocess.check_output(
            ["git", "-C", str(path), "rev-parse", "HEAD"], text=True
        ).strip()
    # Freeze installed Pi code as well as the reproducible dependency lock.
    tree = hashlib.sha256()
    for p in sorted((base / "node_modules").rglob("*")):
        if p.is_file() and p.suffix in (".js", ".mjs", ".json", ".cjs", ".node"):
            tree.update(str(p.relative_to(base)).encode() + b"\0")
            tree.update(hashlib.sha256(p.read_bytes()).digest())
    values["pi-dependencies"] = tree.hexdigest()
    values["engine"] = fingerprint()
    return values


def plan(seed, reviews, spares, track="autonomous"):
    need(track in ("controlled", "autonomous"), "track")
    need(
        type(seed) == int
        and 1000 <= seed < 2**31 - 10
        and type(reviews) == int
        and 1 <= reviews <= 12
        and type(spares) == int
        and 0 <= spares <= 300,
        "design",
    )
    roster = json.loads((ROOT / "official-roster.json").read_text())
    need(
        tuple(x["id"] for x in roster["entrants"]) == NAMES
        and roster["controls"] == ["rules", "idle"],
        "roster drift",
    )
    source = json.loads((ROOT / "calibration.json").read_text())
    contract = source["contract"]
    contract.update(
        build=(ROOT / "fixtures/gen6/brain.image").read_text().strip(),
        max_input=65536,
        tokens=reviews * (65536 + 8192),
        micro=reviews * 491520,
    )
    need(
        source["transport"] == "oauth"
        and contract["model"] == oauth.MODEL
        and source["effort"] == "medium",
        "provider",
    )
    paiza = (ROOT / "adapters/paiza62/image.id").read_text().strip()
    spec = json.loads(
        subprocess.check_output(["docker", "image", "inspect", "sha256:" + paiza])
    )[0]
    need(
        spec["Id"] == "sha256:" + paiza
        and not spec["Config"].get("Volumes")
        and spec["Config"]["Entrypoint"]
        == ["python", "-B", "-S", "-m", "paiza.client"],
        "Paiza image mismatch",
    )
    image = contract["build"]
    cfg = json.loads(
        subprocess.check_output(["docker", "image", "inspect", "sha256:" + image])
    )[0]
    need(
        cfg["Id"] == "sha256:" + image
        and not cfg["Config"].get("Volumes")
        and cfg["Config"]["Entrypoint"] == ["python", "-I", "-B", "/minimal.py"],
        "untrusted image",
    )
    shape = pilot.draft(image, reviews, "oauth")
    pilot.validate(shape | dict(contract=contract, expires=int(time.time()) + 600))
    cells = []
    for index in range(10):
        # Rotate order to balance provider drift over a long run.
        arms = NAMES[index % len(NAMES) :] + NAMES[: index % len(NAMES)]
        for price in ("A", "B"):
            for noise in ("low", "high"):
                for arm in ("rules", "idle", *arms):
                    cells.append(
                        dict(
                            seed=seed + index,
                            arm=arm,
                            price=price,
                            noise=noise,
                            repeat=1,
                        )
                    )
                if price == "A" and noise == "low":
                    cells.extend(
                        dict(
                            seed=seed + index, arm=a, price=price, noise=noise, repeat=2
                        )
                        for a in reversed(arms)
                    )
    return dict(
        scope="g62-brain-official",
        track=track,
        brain_version=BRAIN_VERSION,
        paiza_build=paiza,
        transport="oauth",
        effort="medium",
        endpoint=oauth.URL,
        expires=0,
        seed=seed,
        contract=contract,
        cells=cells,
        pins=pins(),
        reviews=reviews,
        spares=spares,
        cap=50 * len(NAMES) * reviews + spares,
    )


def execute(g, cell, directory, ledger, transport):
    key = digest(cell)
    cfg = g["contract"]
    model = cell["arm"] in NAMES
    recipe = Recipe(
        seed=cell["seed"],
        price=cell["price"],
        noise=cell["noise"],
        months=12,
        strategy="idle" if cell["arm"] == "idle" else "rules",
    )
    campaign = NativeCampaign(g, cell, ledger, transport)
    client = process = None
    try:
        if model:
            process = Cell(campaign.g["contract"]["build"])
            client = Bridge(
                process.exchange,
                price=cell["price"],
                calls=g["reviews"],
                tokens=cfg["tokens"],
                limit_micro=cfg["micro"],
                campaign=campaign,
                cell=key,
            )
        report = run(
            recipe,
            client,
            path=directory / "examiner.db",
            replay=True,
            brain=campaign.brain,
        )
    finally:
        if process:
            process.close()
    audit(directory / "examiner.db", report["head"], report)
    artifact = dict(
        study=digest(g),
        cell=cell,
        report=report,
        brain=campaign.brain.archive(),
        steps=campaign.steps,
        usage=campaign.usage,
    )
    (directory / "result.json").write_text(pack(artifact))
    return digest(artifact)


def dispatch(grantfile, confirm):
    state = Path.home() / ".kurultai" / "official62"
    signers = state / "allowed_signers"
    need(
        signers.is_file()
        and not signers.is_symlink()
        and not signers.stat().st_mode & 0o022,
        "missing trusted signers",
    )
    raw = grantfile.read_bytes()
    subprocess.run(
        [
            "ssh-keygen",
            "-Y",
            "verify",
            "-f",
            str(state / "allowed_signers"),
            "-I",
            "benchmark-owner",
            "-n",
            "kurultai-g62-official",
            "-s",
            str(grantfile) + ".sig",
        ],
        input=raw,
        check=True,
    )
    g = json.loads(raw)
    need(
        digest(g) == confirm
        and type(g["expires"]) is int
        and g["expires"] > time.time() + 60,
        "approval",
    )
    need(
        pack(
            plan(g["seed"], g["reviews"], g["spares"], g["track"])
            | dict(expires=g["expires"])
        )
        == pack(g),
        "study drift",
    )
    oauth.credentials()
    root = state / confirm
    if root.exists():
        need(
            (root / "ledger.db").is_file() and (root / "ledger.db").stat().st_size > 0,
            "missing ledger",
        )
    else:
        root.mkdir()
        (root / "grant.json").write_bytes(raw)
    with (root / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        ledger = Ledger(root / "ledger.db", g)

        def open_transport(body):
            need(time.time() + 60 < g["expires"], "expired")
            return oauth.post(body)

        registry = {}
        for cell in g["cells"]:
            need(time.time() < g["expires"], "expired")
            key = digest(cell)
            final = root / key
            if final.exists():
                artifact = json.loads((final / "result.json").read_text())
                need(
                    artifact["study"] == confirm
                    and artifact["cell"] == cell
                    and digest(artifact) == (final / "seal").read_text(),
                    "result drift",
                )
                audit(
                    final / "examiner.db",
                    artifact["report"]["head"],
                    artifact["report"],
                )
                registry[key] = digest(artifact)
                continue
            attempt = Path(tempfile.mkdtemp(dir=root, prefix="attempt-"))
            try:
                seal = execute(g, cell, attempt, ledger, open_transport)
            except Incomplete as error:
                (attempt / "incomplete.json").write_text(
                    pack(dict(cell=cell, reason=str(error)))
                )
                registry[key] = None
                continue
            (attempt / "seal").write_text(seal)
            attempt.rename(final)
            registry[key] = seal
        (root / "registry.json").write_text(pack(registry))
        print(
            pack(
                dict(
                    completed=sum(bool(v) for v in registry.values()),
                    registry=digest(registry),
                    ranking=False,
                )
            )
        )


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["preview", "dispatch"])
    p.add_argument("file", type=Path)
    p.add_argument("--seed", type=int)
    p.add_argument(
        "--track", choices=("autonomous", "controlled"), default="autonomous"
    )
    p.add_argument("--reviews", type=int, default=12)
    p.add_argument("--spares", type=int, default=0)
    p.add_argument("--confirm")
    args = p.parse_args()
    if args.action == "preview":
        g = plan(args.seed, args.reviews, args.spares, args.track)
        with args.file.open("x") as out:
            json.dump(g, out, indent=2)
        print(pack(dict(dispatch=False, cells=len(g["cells"]), cap=g["cap"])))
    else:
        dispatch(args.file, args.confirm)


if __name__ == "__main__":
    main()
