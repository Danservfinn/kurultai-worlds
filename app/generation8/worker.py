"""Single synthetic worker for an isolated installed interpreter."""

import json
import sys

from .evaluation import audit
from .runtime import Company
from .studio import create


def study(root, request):
    folder = create(root, request)
    w = Company(folder / "world.sqlite")
    try:
        w.until("2027-01-14T23:59:59")
        result = audit(w)
        return {
            "id": folder.name,
            "day": result["day"],
            "seal": result["seal"],
            "served": w.state["served"],
            "visit": bool(w.state.get("visit")),
            "synthetic": True,
        }
    finally:
        w.close()


if __name__ == "__main__":
    print(json.dumps(study(sys.argv[1], json.load(sys.stdin))))
