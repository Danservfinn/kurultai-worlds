"""Use only synthetic inputs. No live data connections or automatic changes."""

import argparse
import json
from pathlib import Path

from app.generation5.calibration import History, backtest, example


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--history", type=Path)
    args = parser.parse_args()
    if args.history and args.history.stat().st_size > 1048576:
        parser.error("History too large")
    h = (
        History.model_validate_json(args.history.read_bytes())
        if args.history
        else example()
    )
    report = backtest(h)
    args.destination.mkdir()
    for name, data in [
        ("history", h.model_dump()),
        ("report", report),
        ("schema", History.model_json_schema()),
    ]:
        with (args.destination / (name + ".json")).open("x") as f:
            json.dump(data, f, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
