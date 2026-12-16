# Kurultai Worlds

**Can an AI run a business for a year, keep its promises and make money?**

Kurultai Worlds gives each operator a fictional company, a private Company Brain and a budget. A simulator generates work, enforces constraints and closes the books. An independent piece of code verifies what happened. Operators face matched conditions so you can compare the consequences of their decisions.

**Generation 6.2** · Synthetic HVAC company · Five harnesses · Two controls · Two tracks
[Try a fixture](#try-a-fixture) · [Architecture](#architecture) · [Benchmark design](#benchmark-design) · [Operator setup](docs/operators.md)

The [official roster](official-roster.json) ships with dispatch disabled and zero approved calls. This repository contains the engine and evaluation protocol. No rankings are published.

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
| Harnesses | Claude Code, Hermes, Pi, DeepSeek Harness and Paiza |
| Controls | Rules-based operator and idle operator, each with its own Brain |
| Conditions | 10 seeds × 2 price settings × 2 noise settings × 7 operators = 280 company years |
| Repeatability | Repeat the five harnesses for each low-noise A seed, adding 50 years |
| Total | **330 cells per track** including 250 model-operated years and 80 controls |
| Inference | Astra Medium via the host OAuth broker. At 12 reviews per model year, the ceiling is 3,000 ordinary calls per track before separately authorized spares. |

Compare matched cells first. Report repeat variation and incomplete cells alongside profit, costs and vetoes. Price labels A and B currently have identical [token rates](calibration.json). Check the actual contract before attributing a difference to inference prices.

**Interpretation matters.** Paiza runs persistent restricted programs and uses its own triggers. The other clients share a scheduled policy loop with early reviews for certain alerts in autonomous mode. Track differences therefore include review timing and access to tools. The Brain's comparison uses trailing profit and supplied increments. It cannot prove causality or forecast the return of a real business without calibration.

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

This standalone snapshot excludes the Back Office application, live business data, credentials, grants and historical run directories. Earlier research launchers have separate prerequisites. The official five-harness design lives in Generation 6.2.
