"""Render one synthetic fixed-policy scenario. No dispatch, adapters or external data."""

import argparse
import json
from pathlib import Path

from app.generation5.schema import Recipe
from app.generation5.studio import generate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recipe", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    if args.recipe.stat().st_size > 131072:
        parser.error("Use a recipe of at most 128 KiB.")
    recipe = Recipe.model_validate_json(args.recipe.read_bytes())
    outcome = generate(recipe)
    with args.result.open("x", encoding="utf-8") as target:
        json.dump(outcome, target, allow_nan=False)
    for name, firm in outcome["proposal"]["companies"].items():
        print(name, firm["executive_coverage"])
    print(f"Saved synthetic comparison to {args.result}")


if __name__ == "__main__":
    main()
