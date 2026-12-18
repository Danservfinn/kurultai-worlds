#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
here="$PWD"
mkdir -p artifacts/gen8
.venv/bin/python -m hatchling build -t wheel -d artifacts/gen8
D=$(mktemp -d)
trap 'rm -rf -- "$D"' EXIT
cp artifacts/gen8/kurultai_worlds-6.2.0-py3-none-any.whl "$D/"
uv export --frozen --no-emit-project -o "$D/requirements.txt" >/dev/null
cd "$D"
uv venv --offline --python 3.12 v
uv pip install --python v/bin/python -r requirements.txt --quiet
uv pip install --offline --python v/bin/python --no-deps *.whl --quiet
function offline_control() {
    v/bin/python -I -m kurultai_worlds.continuous smoke.sqlite "$@"
}
offline_control create > create.json
offline_control advance --days 14 > advance.json
offline_control replay --output copy.sqlite > replay.json
offline_control verify > verified.json
offline_control timeline --output timeline.html >/dev/null
v/bin/python -I - <<'PY'
import json, sqlite3
a=json.load(open("advance.json"))
assert a==json.load(open("verified.json"))==json.load(open("replay.json"))
assert sqlite3.connect("smoke.sqlite").execute("select sum(earned),sum(earned-cost) from history where month like '2026-%'").fetchone()==(520000000,49400000)
print(a['seal'],a['events'])
PY
cp timeline.html verified.json "$here/artifacts/gen8"
shasum -a 256 *.whl

cp -R "$here/verification/gen8" probes
v/bin/python -I -m pytest -q probes --tb=short --junitxml="$here/artifacts/gen8/independent.xml"
v/bin/python -I - "$here/artifacts/gen8/independent.xml" <<'PYVERIFY'
import sys
import xml.etree.ElementTree as ET
suite = ET.parse(sys.argv[1]).find("testsuite")
assert all(suite.get(field) == "0" for field in ("skipped", "failures", "errors"))
assert {int(case.get("name").split("_")[1]) for case in suite.findall("testcase")} == set(range(1,29))
print("All 28 Generation 8 requirements exercised")
PYVERIFY
if [[ -n "${OFFICE:-}" ]]; then
 mkdir -p app/digital
 mkdir -p app/domain
 cp "$OFFICE"/app/domain/forecasting.py app/domain/
 touch app/__init__.py
 cp "$OFFICE"/app/digital/*.py app/digital/
 cp "$here"/clients/gen8/*.py .
 "$OFFICE"/.venv/bin/python -B check.py "$D/v/bin/python"
fi
