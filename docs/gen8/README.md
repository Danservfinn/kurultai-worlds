# Generation 8 · Oak City Air

Offline engineering preview. All records are fictional. Nothing in this preview qualifies an entrant, dispatches to a model or issues a spending grant.

## Open the studio

After running `uv sync --frozen --group browser` on macOS, open **Oak City Air.command** at the repository root. It starts a loopback server on an available port. Select the feeds, choose a condition, create a company, then advance one day or 14 days. Try the same starting profile with the supplier feed hidden. Filter the timeline for CARY-7. Keep Terminal open and use Control-C to stop. The server never advances a company on page load. Each new page creates a separate workspace on first submission.

The studio writes to `artifacts/gen8/studies/<id>/world.sqlite`. Reopen a saved company via the SDK or CLI. Run on a trusted local account. The studio has no remote access controls. The local Python API accepts trusted responders only. The wire interface validates frames but does not sandbox third-party programs.

## Reproduce the developer checks

Use a clean Python 3.12 environment. The first install requires the dependencies in uv.lock. The optional browser checks use installed Google Chrome on macOS. The package version remains 6.2.0 for compatibility. Load the continuous module explicitly.

```sh
uv sync --frozen --group browser
uv pip install hatchling ruff
.venv/bin/python -m pytest -q tests/gen8
bash docs/gen8/verify.sh
.venv/bin/python -m app.generation8.studio artifacts/gen8/studies
```

The shell verifier builds a wheel, installs it outside the checkout, checks the prior-year totals and independently replays the public January fixture. The dependency installer may fetch packages. All simulator operations in the verifier are offline. A new wheel replaces the local preview artifact. Run the script in the isolated checkout only.

## Inspect a synthetic company

```sh
work=$(mktemp -d)
py=.venv/bin/python
"$py" -m kurultai_worlds.continuous "$work/oak.sqlite" create
"$py" -m kurultai_worlds.continuous "$work/oak.sqlite" advance --days 14
"$py" -m kurultai_worlds.continuous "$work/oak.sqlite" verify
"$py" -m kurultai_worlds.continuous "$work/oak.sqlite" replay --output "$work/replay.sqlite"
"$py" -m kurultai_worlds.continuous "$work/oak.sqlite" timeline --output "$work/timeline.html"
```

The reference policy only sees the supplied observations. Use `Company(path, operator=...)` for the responder contract or `WireOperator(exchange)` for a trusted callback exchanging protocol v1 frames. A turn permits one intent against the current object. Read `Reference.respond` for the accepted operations. The synthetic policy includes recurring replenishment and single-action human exceptions. The gateway owns effects and receipts.

There is no automatic retry of an ambiguous call. Inspect pending and supplier receipts first. Use `abandon(event_id)` only to record a hold on an unresolved turn. A turn allowance pauses work until an explicit positive `grant(count)` adds offline turns. This grants no money or provider access. Reconnect the same operator when resuming. Hold an external digest when verifying against tampering.

Each 365 completed local dates saves a dayN.origin database plus a separate dayN follow-up. Keep originals immutable. Open the follow-up explicitly with Company and advance up to 365 days using the reference policy. It cannot enter a second follow-up. Use compare with two matching origins, corresponding copies and an explicit owner hourly value in cents. A missing continuation leaves the total pending. Never sum successive checkpoint values.

The timeline shows the last 500 selected events. The complete local journal is in SQLite. Replay reconstructs recorded turns, revisions, examiner inputs, withdrawals and recorded judgments. Use Company.inject to make external events replayable. Earlier preview databases without the new tables are rejected. Preserve those files and create fresh studies. Use forks for experiments. The studio, CLI and SDK have different scopes. See the [evidence and limitations](readiness.md) before interpreting results.

## Extended verification

Run `OFFICE="$PWD/../backoffice" bash docs/gen8/verify.sh` from this checkout to include the authenticated product integration check. This copies the digital modules and forecasting dependency into the disposable test directory and uses the existing Back Office Python interpreter with bytecode writes disabled. The private router in clients/gen8/product.py accepts a verified Access dependency, the installed Worlds interpreter and a private study directory. GET /v1/worlds/oak obtains the current revision. POST to that path accepts revision, request_id, feeds and variant. Only the synthetic Oak fixture is eligible.

The continuous SDK exposes backtest, experiment, panel, trace, annual, prepare_transfer and transfer. Keep the examiner directory private. Publish only the commitment before exposing a fresh study via the operator protocol. Set a stable operator_id on the host when using a transport. A local identity fingerprint detects accidental mismatches and cannot authenticate an untrusted process. Keep untrusted callers outside the process and filesystem.

Set hour_cents, turn_cents and discount_bps before reviewing outcomes. Compute cost uses observed turns and the supplied price. A pending judge disagreement or incomplete follow-up leaves total value unset. Market changes belong in both matched copies. Use the dayN.origin snapshots to compare earlier checkpoints after the active companies have advanced.
