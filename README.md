# Agentic Nix Packaging on a Fixed NixBench Subset

This repository accompanies a partial replication of the evaluation protocol in [Table 4 of Vibenix](https://arxiv.org/abs/2610.24712v2). We ran Sol, Luna, and nano on the same 50 NixBench tasks and evaluated their outputs separately from generation. It is not a rerun of the full benchmark or a comparison in which only the model changed.

**Read the report:** [PDF](report/Hosseini_vibenix-research-report.pdf) · [LaTeX source](report/vibenix-table4-research-report.tex)

**Inspect the evidence:** [Task outcomes](results/task-outcomes.csv) · [Cohort status and dates](results/cohorts.json) · [Resource accounting](results/resource-accounting.json)

## Main results

| Configuration | Recipes saved | Base passes | Additional passes |
|---|---:|---:|---:|
| Sol, original | 42/50 | 30/37 | 30/37 |
| Luna, original | 38/50 | 25/37 | 25/37 |
| Nano, effective cohort | 34/50 | 24/37 | 24/37 |

The three configurations had the same 37 reference-eligible tasks. The other 13 remain in the generation denominator but do not count as validation passes. A saved recipe is not necessarily a validated recipe.

We repaired failures in token accounting, build diagnostics, and cleanup, then ran **separate recovery attempts on selected tasks**. Counting success on either attempt, Sol reached **46/50 saves and 32/37 passes** on each validation measure; Luna reached **41/50 and 29/37**. These are cumulative, multi-attempt results, not revised original scores. The report explains the `openai-harmony` tokenizer crash and why the gains cannot be attributed to the patch alone.

Nano’s separate nine-task follow-up at **32,768 tokens per response** saved **3/9 recipes** and passed **1/4 eligible tasks** on both validation measures. `kserve-storage` was the sole pass. Two other saves had no reference checks. See the [follow-up report](results/supporting/nano-budget32k-final-report.md) and [task-level accounting](results/supporting/nano-budget32k-final-accounting.json). These results leave the initial 50-task scores unchanged. Actual provider billing was not verified.

## Recompute the outcome summaries

The offline summarizer reproduces the initial, cumulative recovery, and response-budget outcome summaries. It needs Python 3.11 or later, but no Nix installation, credentials, or model calls.

Timing, token, and reference-pricing tables are supplied separately as [resource accounting](results/resource-accounting.json) and [supporting JSON](results/supporting/final-timing-token-pricing-comparison.json). The outcome summarizer does not regenerate those tables.

```console
python -I scripts/summarize_public_results.py
python -I tests/test_public_results.py
```

| Directory | Contents |
|---|---|
| [`report/`](report/) | Report and experimental procedure |
| [`protocol/`](protocol/) | Frozen task list and selection metadata |
| [`configs/`](configs/) | Recorded settings and study configurations |
| [`results/`](results/) | Sanitized outcome rows, cohort timestamps, and resource subtotals |
| [`scripts/`](scripts/) and [`tests/`](tests/) | Study implementation, accounting and validator helpers, and regression tests |
| [`patches/`](patches/) | Recorded environment and harness patches, with checksums |
| [`recipes/`](recipes/) | Saved package recipes from the initial, recovery, and follow-up runs |

See [Reproduction and code guide](docs/reproduction.md) for the software revisions, the test commands, and the distinction between what can be rerun from this repository and what depended on the original deployment.
