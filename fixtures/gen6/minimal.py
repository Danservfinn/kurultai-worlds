"""One persistent policy per simulated interval. Only public event data enters requests."""

import json
import sys

policy = {}
next_due = 0
waiting = False
for line in sys.stdin:
    packet = json.loads(line)
    now = packet["time"]
    if waiting:
        policy = packet["result"]["decision"]
        waiting = False
    elif packet["remaining_calls"] and (now >= next_due or packet.get("review_due")):
        next_due = now + max(1, (525600 - now) // packet["remaining_calls"])
        waiting = True
        print(
            json.dumps(
                dict(
                    ack=packet["ack"],
                    op="infer",
                    data=json.dumps(
                        dict(
                            event=packet["event"],
                            observation=packet["result"],
                            prior=policy,
                        )
                    ),
                )
            ),
            flush=True,
        )
        continue
    print(json.dumps(dict(ack=packet["ack"], op="act", data=policy)), flush=True)
