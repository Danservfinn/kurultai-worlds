"""Two synthetic turns only. No study loop, key or HTTP."""

import sqlite3
import sys
from .pilot import Supervisor, draft, digest, need, Cell, Bridge


def probe(image):
    g = draft(image, 1)
    c = g["contract"]
    c.update(
        model="synthetic-2026-01-01",
        tokenizer="fixture",
        max_input=12000,
        max_output=512,
        tokens=12512,
        micro=25024,
        rpm=1000,
        rates={k: dict(fresh=2000, cached=1000, output=2000) for k in "AB"},
    )
    g["expires"] = 4102444800
    cell = g["study"]["plan"]["cells"][1]

    def fixture(body):
        return dict(
            id="offline",
            model=body["model"],
            status="completed",
            reasoning={"effort": "medium"},
            output=[
                dict(
                    type="message",
                    content=[dict(type="output_text", text='{"price":111}')],
                )
            ],
            usage=dict(
                input_tokens=30,
                output_tokens=10,
                total_tokens=40,
                input_tokens_details=dict(cached_tokens=5),
            ),
        )

    supervisor = Supervisor(g, cell, sqlite3.connect(":memory:"), fixture)
    process = Cell(image)
    try:
        b = Bridge(process.exchange, campaign=supervisor, cell=digest(cell), calls=1)
        for n in (0, 1):
            need(b.turn(dict(time=n, id="synthetic"))[0].price == 111, "policy lost")
        need(supervisor.reconcile(b.cell, b.usage, 1)["cost_micro"] == 75, "meter")
    finally:
        process.close()
    print("Two fixture turns verified. No provider calls.")


if __name__ == "__main__":
    probe(sys.argv[1])
