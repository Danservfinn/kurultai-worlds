"""Offline full native turns with a synthetic provider and real receipt replay."""

import json, tempfile, time
from pathlib import Path
from .official import Ledger, NativeCampaign, NAMES, ROOT, digest
from .runtime import Bridge
from . import pilot


def fixture(body):
    return dict(
        id=digest(body),
        model=body["model"],
        status="completed",
        reasoning={"effort": "medium"},
        output=[
            dict(
                type="message",
                content=[dict(type="output_text", text='{"price":107,"verify":true}')],
            )
        ],
        usage=dict(
            input_tokens=30,
            output_tokens=10,
            total_tokens=40,
            input_tokens_details=dict(cached_tokens=5),
        ),
    )


def probe(name, root, track="autonomous"):
    calls = 2 if track == "autonomous" else 1
    g = json.loads((ROOT / "calibration.json").read_text())
    g["contract"]["max_input"] = 65536
    g["contract"]["build"] = (ROOT / "fixtures/gen6/brain.image").read_text().strip()
    g["contract"]["rpm"] = 100000
    g.update(
        scope="g62-brain-official",
        track=track,
        paiza_build=(ROOT / "adapters/paiza62/image.id").read_text().strip(),
        cap=calls,
        reviews=calls,
        spares=0,
        expires=int(time.time()) + 600,
    )
    cell = dict(arm=name, price="A")
    ledger = Ledger(root / (name + track), g)
    seen = []

    def send(body):
        seen.append(body)
        result = fixture(body)
        assert "company_brain" in str(body) and "fixture-evidence" in str(body)
        if calls == 2 and len(seen) == 1:
            result["output"][0]["content"][0]["text"] = json.dumps(
                dict(brain=dict(op="remember", text="verify the shipment"))
            )
            return result
        if calls == 2:
            assert "verify the shipment" in str(body)
        if name == "Paiza":
            result["output"][0]["content"][0]["text"] = json.dumps(
                dict(
                    program=dict(
                        purpose="fixture quote",
                        save=True,
                        code="{'accept':True,'price':107,'request_owner':False}",
                    )
                )
            )
        return result

    for _ in range(2):
        campaign = NativeCampaign(g, cell, ledger, send)
        campaign.brain.publish("mandate", "fixture-evidence", True)
        process = pilot.Cell(campaign.g["contract"]["build"])
        try:
            b = Bridge(
                process.exchange, campaign=campaign, cell=digest(cell), calls=calls
            )
            choice = b.turn(
                dict(
                    time=0,
                    id="fixture",
                    company="hvac",
                    flagged=False,
                    unit_price=10000,
                    terms={"price_cents": 10000},
                    owner_remaining=480,
                    market=100,
                    available={},
                    minute=0,
                    minutes=60,
                    zone=1,
                    mail=None,
                    tax_percent=5,
                )
            )[0]
            assert choice.price == 107, choice
            assert campaign.reconcile(b.cell, b.usage, 1)["cost_micro"] == 328 * calls
            assert not b.left and len(campaign.brain.notes) == calls - 1
        finally:
            process.close()
    assert len(seen) == calls
    return dict(
        name=name,
        track=track,
        wire=digest(seen[0]),
        fixture_requests=len(seen),
        replay=True,
    )


def main():
    with tempfile.TemporaryDirectory() as d:
        for track in ("autonomous", "controlled"):
            for name in NAMES:
                print(json.dumps(probe(name, Path(d), track)), flush=True)


if __name__ == "__main__":
    main()
