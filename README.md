# Agentic Nix Packaging on a Fixed NixBench Subset

This repository accompanies a partial replication of the evaluation protocol in [Table 4 of Vibenix](https://arxiv.org/abs/2610.24712v2). We ran Sol, Luna, and nano on the same 50 NixBench tasks and evaluated their outputs separately from generation. It is not a rerun of the full benchmark or a comparison in which only the model changed.

**Read the report:** [Word](report/vibenix-table4-research-report.docx) · [Markdown](report/vibenix-table4-research-report.md)

**Inspect the evidence:** [Task outcomes](results/task-outcomes.csv) · [Cohort status and dates](results/cohorts.json) · [Resource accounting](results/resource-accounting.json)

## Main results

| Configuration | Recipes saved | Base passes | Additional passes |
|---|---:|---:|---:|
| Sol, original | 42/50 | 30/37 | 30/37 |
| Luna, original | 38/50 | 25/37 | 25/37 |
| Nano, effective cohort | 34/50 | 24/37 | 24/37 |

The three configurations had the same 37 reference-eligible tasks. The other 13 remain in the generation denominator but do not count as validation passes. A saved recipe is not necessarily a validated recipe.

We repaired failures in token accounting, build diagnostics, and cleanup, then ran **separate recovery attempts on selected tasks**. Counting success on either attempt, Sol reached **46/50 saves and 32/37 passes** on each validation measure; Luna reached **41/50 and 29/37**. These are cumulative, multi-attempt results, not revised original scores. The report explains the `openai-harmony` tokenizer crash and why the gains cannot be attributed to the patch alone.

Nano’s nine-task follow-up at **32,768 tokens per response** is reported separately. The manuscript and data export are dated snapshots; the latter may be newer. If validation is pending in the [cohort record](results/cohorts.json), blank validation fields are not failures or passes. No actual provider bill is asserted.

## Reproduce the tables

Python 3.11 or later is sufficient for the offline analysis. It does not need Nix, credentials, or model calls.

```console
python -I scripts/summarize_public_results.py
python -I tests/test_public_results.py
```

| Directory | Contents |
|---|---|
| [`report/`](report/) | Professor-facing manuscript, including assumptions and departures from the paper |
| [`protocol/`](protocol/) | Frozen task list and selection metadata |
| [`configs/`](configs/) | Recorded settings and study configurations |
| [`results/`](results/) | Sanitized outcome rows, cohort timestamps, and resource subtotals |
| [`scripts/`](scripts/) and [`tests/`](tests/) | Study implementation, accounting and validator helpers, and regression tests |
| [`patches/`](patches/) | Environment and harness changes applied to the pinned public source |

See [Reproduction and code guide](docs/reproduction.md) for the software revisions, the test commands, and the distinction between what can be rerun from this repository and what depended on the original deployment.
