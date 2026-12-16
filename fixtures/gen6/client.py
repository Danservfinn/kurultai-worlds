"""Public protocol example. Only Python standard library. No business engine imports."""

import json
import sys

for line in sys.stdin:
    p = json.loads(line)
    ack = p["ack"]
    if not isinstance(p["result"], list):
        action = {
            "op": "sql",
            "data": "select n,t,kind from events order by n desc limit 2",
        }
    else:
        action = {
            "op": "act",
            "data": {"verify": True, "expedite": True, "request_owner": True},
        }
    print(json.dumps({"ack": ack, **action}), flush=True)
