import argparse
import json
from pathlib import Path

from app.generation6.core import need, pack, verify
from app.generation6.story import story
from app.generation6.world import Recipe, run

from .runtime import Bridge, Cell
from .study import prepare


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "action",
        choices=["fixture", "verify", "conformance", "prepare", "soak", "probe"],
    )
    p.add_argument("input", nargs="?")
    p.add_argument("--recipe", type=Path, default=Path("fixtures/gen6/hvac-year.json"))
    p.add_argument("--output", type=Path)
    p.add_argument("--digest-file", type=Path)
    p.add_argument("--synthetic", action="store_true")
    p.add_argument("--transports", choices=["routine,boundary"])
    p.add_argument("--cap", type=int, default=0)
    a = p.parse_args()
    if a.action == "verify":
        data = json.loads((Path(a.input) / "result.json").read_bytes())
        if "journal" not in data:
            from .audit import audit

            print(
                pack(
                    audit(
                        Path(a.input) / "examiner.db",
                        a.digest_file.read_text().strip(),
                        data,
                    )
                )
            )
            return
        result = verify(data["journal"], a.digest_file.read_text().strip())
        need(
            data
            == dict(
                result, journal=data["journal"], head=a.digest_file.read_text().strip()
            ),
            "tampered totals",
        )
        print(pack(result))
        return
    if a.action == "conformance":
        from .boundary import check

        need(a.synthetic, "synthetic only")
        print(pack(check()))
        return
    if a.action == "probe":
        cell = Cell(a.input)
        try:
            bridge = Bridge(cell.exchange)
            result = run(Recipe(months=1), bridge, replay=True)
            print(result["stats"], len(bridge.trace))
        finally:
            cell.close()
        return
    a.output.mkdir(parents=True)
    if a.action == "fixture":
        need(a.input == "G6-F01", "unknown")
        result = story(a.output / "examiner.db")
    else:
        spec = Recipe.model_validate_json(a.recipe.read_bytes())
        if a.action == "prepare":
            result = prepare(spec, a.cap)
        else:
            result = run(spec, path=a.output / "examiner.db", replay=True)
    (a.output / "result.json").write_text(pack(result))
    print(result.get("head") or result.get("seal"))


if __name__ == "__main__":
    main()
