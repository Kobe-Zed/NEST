# NEST: Necessity-Guided Security Patch Recovery

This is the implementation repository for the paper **"From Relatedness to
Necessity: Recovering Security Patches from Entangled Commits"**.

This repository implements the paper pipeline in `NEST.pdf`:

1. Specification construction (`Se`, `Sa`)
2. Commit decomposition into semantic change units
3. Dependency-aware counterfactual probing
4. Patch synthesis with dependency support and minimization

The default runtime follows the paper's networked multi-agent setting. By
default, `NestPipeline()` and all recovery scripts use `--mode agent`, which
invokes an OpenAI-compatible LLM Agent for specification construction and
counterfactual probing when API credentials are configured. A deterministic
static mode is kept as `--mode static` for tests, debugging, and offline runs.

Agent mode is configured through environment variables:

- `NEST_AGENT_API_KEY` or `OPENAI_API_KEY`
- `NEST_AGENT_BASE_URL` (default: `https://api.openai.com/v1`)
- `NEST_AGENT_MODEL` (default: `gpt-4o`)
- `NEST_AGENT_TIMEOUT` (default: `60`)

If Agent mode is requested but no API key is configured, the code falls back to
the static implementation so that the repository remains runnable out of the
box. For paper-aligned experiments, configure the Agent environment variables.

## Repository Layout

- `nest/`: core NEST implementation
- `scripts/run_nest.py`: run recovery on one case or a dataset
- `scripts/evaluate.py`: evaluate recovered boundaries against `ground_truth.txt`
- `scripts/export_patch.py`: export a standalone recovered patch
- `scripts/summarize_dataset.py`: inspect dataset size and labels
- `dataset/`: local benchmark cases
- `PicScript/`: plotting scripts already present in the original workspace
- `tests/`: regression tests

## Data Format

Each benchmark case should contain:

- `diff_clean.txt` or `diff.txt`: unified diff from vulnerable/pre version to fixed/post version
- `ground_truth.txt`: labeled changed statements grouped by `Patch N`, with `Sec` marking the necessary security boundary
- `a/`: pre-patch source tree
- `b/`: post-patch source tree
- `commits/` (optional): commit messages and contextual patch text

The loader discovers cases recursively, so both `dataset/nginx` and
`dataset/openssl/pq` style layouts are supported.

## Quick Start

Run one case:

```powershell
python scripts/run_nest.py --case dataset/openssl/pq --output outputs/nest
```

Run one case offline:

```powershell
python scripts/run_nest.py --case dataset/openssl/pq --output outputs/nest --mode static
```

Run every discovered case:

```powershell
python scripts/run_nest.py --dataset dataset --output outputs/nest
```

Evaluate the whole local dataset:

```powershell
python scripts/evaluate.py --dataset dataset --output outputs/evaluation.json
```

Export a recovered patch:

```powershell
python scripts/export_patch.py --case dataset/openssl/pq --output outputs/pq.patch
```

Summarize the dataset:

```powershell
python scripts/summarize_dataset.py --dataset dataset
```

Run tests:

```powershell
python -m unittest discover -s tests
```

## Paper-to-Code Mapping

- Specification Agent: `nest/specification.py`
- Decomposition Agent: `nest/decomposition.py`
- Dependency Graph: `nest/dependency.py`
- Counterfactual Probing, Algorithm 1: `nest/probing.py`
- Synthesis Agent: `nest/synthesis.py`
- Networked Agent client: `nest/agent_client.py`
- Metrics: `nest/metrics.py`
- Patch reconstruction: `nest/diff_parser.py`

