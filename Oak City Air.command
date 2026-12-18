#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
exec .venv/bin/python -c '
from pathlib import Path
import webbrowser
from app.generation8.studio import server
with server(Path("artifacts/gen8/studies")) as srv:
    url=f"http://127.0.0.1:{srv.server_port}/"
    print("Open", url, "in a browser. Press Control-C to stop.")
    webbrowser.open(url)
    srv.serve_forever()
'
