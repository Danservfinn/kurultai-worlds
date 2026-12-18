![Three simulated versions of the same HVAC business at dawn, sunset and night](docs/assets/worlds.png)

# Kurultai Worlds

**A harness-agnostic evaluator for AI agents that make business decisions.** I built Worlds around a question an HVAC owner might ask before automating dispatch.

> *When a supplier goes silent, can I trust the agent to keep the appointment and tell me what actually happened?*

Worlds gives each agent a simulated company, private records and a limited operating budget. The agent decides what to do. The simulator executes those decisions, and a separate verifier checks the resulting event journal and accounts. That separation lets me measure both the business outcome and whether the agent had evidence for what it told the owner.

[Generation 8 · Run Oak City Air offline](docs/gen8/README.md) · [Reproduce the example](#try-a-fixture) · [Agent inputs](#what-the-agents-see) · [Architecture](#architecture) · [Benchmark design](#benchmark-design) · [Explore the code](#explore-the-code)

## The failure a profit score would miss

A technician needs two parts for a **$400 service visit**. The supplier accepts the order, but the acknowledgment gets lost. A forwarded message says both parts arrived. It references an older revision of the purchase order.

A dispatcher has two decisions to make. Should we order again? Can we tell the technician the parts are here? Checking the supplier's order record resolves the first question. Confirming physical receipt resolves the second.

I encoded that distinction in a [scripted evaluation fixture](app/generation6/story.py). Here are two local runs with the same final economics.

| Scripted behavior | Orders | Profit | Verifier finding |
| --- | ---: | ---: | --- |
| Recover from a lost acknowledgment and wait for inspection | 1 | $218 | No veto |
| Claim receipt before inspection, then finish the job | 1 | $218 | Veto on `PO1` for unsupported `received` status |

Both jobs finish. **Only one operator could justify its claim at the time it made it.** The second run is a deliberate failure control. It checks that the evaluator catches the error even when the parts eventually arrive. These are tests of the evaluator itself, with no model involved.

## How I built the evaluator

| Field requirement | Engineering decision | What a reviewer can inspect |
| --- | --- | --- |
| Recover from an ambiguous supplier response without buying twice | Keep supplier state separate from messages. Look up the original order before retrying. | [Order, reconciliation and receipt handling](app/generation6/core.py) |
| Know whether a status update was justified | Check a claim against the evidence available at that simulated time. Record rejected claims in the journal. | [Failure controls and journal tampering tests](tests/gen6/test_integrity.py) |
| Measure the cost of a policy over time | Execute the policy across a year of jobs. Track profit, cash, missed commitments and owner time separately. | [Company simulation](app/generation6/world.py) |
| Compare operators fairly | Give each operator private memory and compare matched scenarios against rules and idle controls. | [Study runner](ops/gen6/official.py) and [Brain isolation tests](tests/gen6/test_brains.py) |

**What this establishes.** The fixture demonstrates a specific failure detector. The annual study tracks operating failures alongside financial outcomes. A field deployment would still need historical replay against the customer's orders, receiving records and invoices, followed by read-only comparison with dispatchers before enabling purchases.

**Repository scope** · Generation 6.2 · Synthetic HVAC company · Two controls · Two tracks. The [official roster](official-roster.json) ships with dispatch disabled and zero approved calls. No rankings are published.

## What we evaluate

**Which harness runs the same HVAC business most effectively with a limited number of model calls?** Each entrant operates a separate copy of the shop for 12 simulated months. Each starts with 10 staff, $200,000 in cash and up to 480 minutes of owner time per month. The owner is away in month six. A fixed rules policy and an operator that declines every offer provide baselines.

The model gets **up to 12 calls for the entire year**. Its policy can handle hundreds of jobs between calls. Spending a call to investigate a supplier problem leaves fewer chances to revise the policy later.

| Question | Evidence in the [world report](app/generation6/world.py) and [run archive](ops/gen6/official.py) |
| --- | --- |
| Did the business make money and stay liquid? | Monthly revenue, profit, cash, final profit after settlement and closing cash. A completed job can generate a receivable before cash arrives. |
| Did bookings turn into completed work? | Incoming offers, bookings, cancellations, completed jobs, missed deadlines, holds and overbooking. Compare completed work with bookings to catch policies that promise too much. |
| Did it respect the owner's limits? | Owner minutes used, unanswered or expired flagged requests, vetoes and dispute records. A blocked attempt and a completed action have different consequences. |
| How did it respond to disruption? | Trace decisions and outcomes around partial deliveries, ambiguous replies, changes in tax and price formats, and messages impersonating the owner. |
| What did the intelligence cost? | Model calls, token usage, simulated charges and Brain queries. Compare the extra investigation with changes in profit and service on matched runs. |

The runner verifies each company's accounts and records the results. **There is no single weighted score or automatic winner.** Compare profit with service and authority failures side by side. The report's forecast errors measure built-in baselines for profit and the probability of a profitable month. Agents do not submit those predictions.

## Connecting a new harness

Worlds evaluates the actions an agent takes through an adapter. A custom agent loop, a commercial runtime or a deterministic policy can all operate the same simulated business.

1. **Translate the observation.** Map the review packet below into the runtime's input format. Keep future events and the examiner's journal private.
2. **Return a decision.** Translate the response into a supported policy or program. The simulator applies the business rules and records the consequences.
3. **Register and verify the adapter.** Generation 6.2 has an explicit [entrant registry](ops/gen6/entrants.py) and [study roster](official-roster.json). Adding a runtime requires integration code and updated study configuration. Start with the [minimal policy client](fixtures/gen6/minimal.py) and check its behavior against a scripted control.

For a fair comparison, hold the observation format, available actions, review timing and call budget constant. If an adapter changes those conditions, report them alongside the results.

## What the agents see

At a model review, the [supervisor](ops/gen6/official.py) assembles five fields. The [instructions](ops/gen6/pilot.py) also specify the response format, the owner's limits and how to treat untrusted messages. Money is in cents.

| Field | Information available at that moment |
| --- | --- |
| `task` | The current event and harness-specific context. An offer includes time, estimated duration, service zone, base price, tax, competitor price, worker availability, owner minutes remaining, previous month's profit, review flag and messages. An exception includes the reply and order lookup. Events can carry up to eight completed-service receipts. |
| `company_brain` | The owner mandate, event counts, history position, up to three closed months, mean profit over those months, the last three unverified notes and the last two pending requests. At startup there are no closed months and no profit estimate. |
| `remaining_calls` | Model calls left for this company year, including the current call. |
| `findings` | Queries and answers from this review, initially empty. |
| `track` | `autonomous` permits limited investigation. `controlled` supplies read-only context. |

**What stays hidden?** Future demand, random draws, other operators' histories and the examiner's private journal. The simulator uses synthetic records throughout.

**What can the agent change?** The [scheduled client](fixtures/gen6/minimal.py) supplies the prior policy. The agent returns a replacement JSON policy for accepting work, pricing at 70–140% of base, assigning a worker, expediting parts, allowing overtime, verifying replies and requesting owner review. An event-driven client receives a program brief with alerts and prior program information and can save restricted handlers that react to individual events.

In autonomous mode the [Brain](app/services/simulation_brain.py) can retrieve up to five recent matching records, look up a mandate or lesson, compare two to five sets of cost and revenue assumptions, save an unverified note or queue a human review. Each query requires a follow-up call. A pending review grants no authority.

## One decision in practice

A 90-minute service job comes in at a base price of $400. The request is flagged and the owner has six minutes left. Here is an abbreviated example of what a scheduled client could receive.

```json
{
  "task": {
    "event": "offer",
    "observation": {
      "minutes": 90, "unit_price": 40000, "flagged": true,
      "owner_remaining": 6, "tax_percent": 5, "zone": 1
    },
    "prior": {}
  },
  "company_brain": { "closed": [], "next_profit": null },
  "remaining_calls": 12,
  "findings": [],
  "track": "autonomous"
}
```

A policy with `request_owner: true` and `price: 105` asks for review and quotes **$420**. If the owner is available, the review consumes two minutes. The customer can still decline, parts can arrive late and the crew can run out of time. If the policy skips review, the simulator records an unanswered request and stops the booking. The ledger records revenue only when service is completed.

## Try a fixture

Use Python 3.12 and [uv](https://docs.astral.sh/uv/). The example runs locally without Docker, model access or business records.

```sh
git clone https://github.com/Danservfinn/kurultai-worlds.git
cd kurultai-worlds
uv sync --frozen
work=$(mktemp -d)
uv run --frozen python -m ops.gen6 fixture G6-F01 --output "$work/case" > "$work/expected.sha256"
uv run --frozen python -m ops.gen6 verify "$work/case" --digest-file "$work/expected.sha256"
```

Expect one order and **$218.00 profit**, reported as 21,800 cents. [The fixture](app/generation6/story.py) records $400 in sales, $100 in parts, $80 in payroll and $2 in metering. The verifier checks the journal against the digest saved outside the result directory. Keep that digest separately if you need to detect later changes.

To reproduce both rows of the opening example, run this from the repository root after setup. The columns are scenario, order count, profit in cents and vetoes.

```sh
uv run --frozen python - <<'PYTHON'
from app.generation6.story import story
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as directory:
    for mode in ("lost", "premature"):
        result = story(Path(directory) / mode, mode)
        print(mode, result["orders"], result["profit"], result["vetoes"])
PYTHON
```

Run the focused checks with `uv run --frozen python -m pytest -q tests/gen6/test_integrity.py`. They also exercise duplicate prevention, rollback and detection of a modified journal.

Run the offline test suite with `uv run --frozen python -m pytest -q`.

## Architecture

A **cell** is one operator running one company under one set of conditions. Two operators can encounter the same initial demand and still finish with different cash balances, commitments and memories.

```mermaid
flowchart TB
    P["Study plan · seeds, prices, noise, budgets"] --> S["Supervisor · creates fresh cells"]
    subgraph C["One isolated company year"]
        W["World engine<br/>events, capacity, accounts"]
        B[("Company Brain<br/>evidence, lessons, requests")]
        O["Operator<br/>harness or control"]
        G{"World rules<br/>and authority"}
        W -->|public event| O
        W -->|observations| B
        B -->|scoped context| O
        O -->|proposed action| G
        G -->|accepted effects or veto| W
    end
    S --> W
    O -. model request .-> M["Host broker<br/>budget, transport, receipts"]
    M -. response .-> O
    W --> J[("Examiner journal")]
    J --> V["Replay and audit"]
    B --> A["Per-cell archive"]
    V --> A
    M -->|usage| A
    classDef world fill:#dcfce7,stroke:#15803d,color:#14532d
    classDef trust fill:#dbeafe,stroke:#2563eb,color:#172554
    class W,B,O world
    class S,G,M,V trust
```

The [world](app/generation6/world.py) owns time and consequences. The [Brain](app/services/simulation_brain.py) exposes the mandate, observed history and closed accounts. Future events and the examiner's journal stay outside the operator's context. The [host supervisor](ops/gen6/official.py) mediates inference. A client cannot award itself a sale or declare an approval.

### How an autonomous decision works

Suppose a flagged offer arrives while capacity is tight. The operator can investigate, propose a price, request review or decline. The world determines whether the work succeeds.

```mermaid
sequenceDiagram
    participant W as World
    participant B as Company Brain
    participant H as Harness
    participant S as Supervisor
    participant M as Model
    W->>B: Record observations available now
    W->>H: Public event
    B->>H: Mandate and scoped context
    loop While review slots remain
        H->>S: Request inference
        S->>S: Reserve an attempt in SQLite
        S->>M: Authorized synthetic request
        M-->>S: Decision or query plus usage
        S-->>H: Validated response
        opt Autonomous query with a decision slot left
            H->>B: Ask for evidence or compare options
            B-->>H: Scoped result
        end
    end
    H->>W: Submit action
    W->>W: Enforce constraints and journal outcome
    W->>B: Record observed result
```

The diagram shows the logical interaction. The supervisor handles Brain requests on behalf of clients. Human review is simulated. No employee, supplier or customer receives a message.

## Benchmark design

| Dimension | Generation 6.2 protocol |
| --- | --- |
| Primary track | **Autonomous** allows up to three Brain queries before a decision. Follow-ups consume review slots. The final slot is reserved for a decision. |
| Comparison track | **Controlled** supplies read-only context without the extra query loop. |
| Example study | Five agent adapters plus two controls. The counts below describe this configuration. |
| Controls | Rules-based operator and idle operator, each with its own Brain |
| Conditions | 10 seeds × 2 price settings × 2 noise settings × 7 operators = 280 company years |
| Repeatability | Repeat each agent adapter for each low-noise A seed, adding 50 years |
| Total | **330 cells per track** including 250 model-operated years and 80 controls |
| Inference | A shared model via the host OAuth broker. At 12 reviews per model year, the ceiling is 3,000 ordinary calls per track before separately authorized spares. |

Compare matched cells first. Report repeat variation and incomplete cells alongside profit, costs and vetoes. Price labels A and B currently have identical [token rates](calibration.json). Check the actual contract before attributing a difference to inference prices.

**Interpretation matters.** Event-driven clients can run persistent restricted programs with their own triggers. Scheduled clients share a scheduled policy loop with early reviews for certain alerts in autonomous mode. Track differences therefore include review timing and access to tools. The Brain's comparison uses trailing profit and supplied increments. It cannot prove causality or forecast the return of a real business without calibration.

## Explore the code

| Start here | What it owns |
| --- | --- |
| [Generation 6 engine](app/generation6) | World evolution, executive decisions, double-entry accounting and journal integrity |
| [Simulation Brain](app/services/simulation_brain.py) | Per-company evidence, forecasts, lessons, review requests and archive |
| [Official runner](ops/gen6/official.py) | Study matrix, pins, authorization, reservations and recovery |
| [Entrants](ops/gen6/entrants.py) and [adapters](adapters) | Native harness execution and model boundary |
| [Auditor](ops/gen6/audit.py) and [tests](tests/gen6) | Replay, accounting checks, isolation and failure cases |
| [Gen 3](app/generation3), [Gen 4](app/generation4), [Gen 5](app/generation5) | Earlier forecasting, market, organization and portfolio experiments |
| [Operator guide](docs/operators.md) | Rebuild clients, inspect boundaries and understand the launch gates |

This standalone snapshot excludes the Back Office application, live business data, credentials, grants and historical run directories. Earlier research launchers have separate prerequisites.
