# Generation 6.2 operator guide

[Architecture and offline fixture](../README.md#architecture) · [Study runner](../ops/gen6/official.py) · [Client boundary](../ops/gen4/sandbox.py)

## Rebuild the clients

The offline Python suite is independent of these steps. The five native integrations target Apple silicon macOS with Docker, Git, Node (tested build environment 26.13.1), npm and the macOS sandbox. The [native bridge](../adapters/legacy/bridge.py) resolves an existing Claude Code installation at `~/.local/bin/claude` and a Hermes checkout and install manifest under `~/.hermes`. Use a dedicated environment with synthetic data.

From the repository root, in a fresh checkout, run the following build steps. The Docker base image and package downloads require network access. No model calls are involved.

```sh
set -e
uv sync --frozen
./scripts/build-clients.sh
(
  cd adapters
  git clone https://github.com/deepseek-ai/deepseek-harness.git deepseek
  git -C deepseek checkout --detach d87fa15ef2c744cab21b4684eb7bd3d882c36a39
  npm ci --ignore-scripts --no-audit --no-fund
  sh build.sh
)
```

The build writes local image IDs to `fixtures/gen6/brain.image` and `adapters/paiza62/image.id`. The base tag can move, so rebuilds can change the IDs. Review any differences before freezing a study. DeepSeek source, installed modules and the compiled bundle stay outside Git. Regenerate the study preview whenever a binary, dependency, image, policy or source file changes.

| Operator | Execution boundary |
| --- | --- |
| Claude Code | Isolated CLI with a loopback Messages broker |
| Hermes | AIAgent with external tools and native memory disabled |
| Pi | Agent Core 0.73.0 with an injected stream function |
| DeepSeek Harness | Bundled Cordis ReactLoopAgent with a supervisor model plugin |
| Paiza | Dedicated Docker client with restricted programs and local authority checks |

The first four share a [scheduled client](../fixtures/gen6/minimal.py). [Paiza](../adapters/paiza62/paiza/client.py) can retain programs between events within a cell. Docker clients run with networking disabled, a read-only root and no host mounts. Native harness processes have separate host restrictions. The simulation Brain is a scoped memory service inside the supervisor, distinct from the Docker image identified by `brain.image`.

## Inspect a study without running it

```sh
out=$(mktemp -d)
for track in autonomous controlled; do
  uv run --frozen python -m ops.gen6.official preview "$out/$track.preview.json" --seed 12000 --track "$track"
done
```

Each preview should print 330 cells, a 3,000-call planning ceiling and `dispatch=false`. The preview expires at zero. The example seed is public and unsuitable for a blind trial. A successful preview checks local pins and study assembly. It does not exercise native model turns.

## Authorization and failure handling

1. Freeze fresh matched seeds and review the plan, inputs, code and image hashes. Keep separate grants for the two tracks.
2. Official dispatch checks an expiring grant, the exact digest and an SSH signature under namespace `kurultai-g62-official` for `benchmark-owner`. The trusted signer file lives outside Git at `~/.kurultai/official62/allowed_signers`. No keys or permissions ship with the repository.
3. The host reserves each outbound attempt durably before provider access. A connection timeout permits one retry only when a signed spare is available. It consumes another reservation. Unknown outcomes, read/write timeouts and exhausted retries leave the cell incomplete. Invalid model or receipt data stops execution.
4. Preserve the external digest, SQLite examiner journal, result, private Brain archive, steps and usage receipts per cell. Store study data outside the checkout. Report incomplete cells and compare only appropriately matched evidence.

Planning ceilings are separate from actual grants. Evaluation rates are synthetic. Keep provider credentials and all run artifacts local.
