# Reproduction and code guide

## 1. Recompute the reported outcomes

From the repository root, use Python 3.11 or later:

```console
python -I scripts/summarize_public_results.py
python -I tests/test_public_results.py
```

Neither command needs Nix, credentials, or an API connection. The input is [`results/task-outcomes.csv`](../results/task-outcomes.csv), a projection of the recorded outcomes, not the original run logs. It contains 183 records: 150 primary outcomes (50 tasks for each of three configurations), 24 selected recovery outcomes, and nine separate response-budget outcomes. Each row is one effective outcome per task and condition, not necessarily one physical start. The 50 task IDs and package versions are in [`protocol/selected_tasks.csv`](../protocol/selected_tasks.csv); [`sample_metadata.json`](../protocol/sample_metadata.json) describes how the sample was selected. The [superseded five-model plan](../protocol/historical/README.md) documents planning history, not additional runs.

- `generation_status` records the effective generation outcome. `not_run` in a dated summary means that no outcome had been recorded for that row at the snapshot; an attempt could already have been in progress. `harness_interrupted` is not a model-quality failure.
- `eligibility` records the result of checking the reference package. Only `eligible` rows count in validation fractions. A blank field means that no validation result was exported; `not_applicable` denotes an inapplicable check. Neither is a pass.
- Blank token counts or times are unknown or not yet recorded, not zero. Cache-read tokens are part of input. Times are summed across attempts, not measured wall-clock makespans.
- Cumulative recovery counts use a union of successful task IDs across the original and recovery conditions. This prevents double-counting a task that saved in both attempts.
- [`results/cohorts.json`](../results/cohorts.json) gives the export timestamps and distinguishes completed validation from a pending snapshot. The summarizer does not generate the resource or pricing tables; those are supplied in [`resource-accounting.json`](../results/resource-accounting.json) and the [timing and pricing analysis](../results/supporting/final-timing-token-pricing-comparison.json). For Luna, use `corrected_combined_known` for the token and reference-price totals. Six additional partial records contribute usage but no verified runner time. The [consolidated evidence snapshot](../results/supporting/consolidated-experiment-data.json) is retained as a historical record; its source hashes refer to the original kit files before publication edits. None of these files establishes actual billing.

The manuscript's comparison with the original Table 4 models uses the `historical_matched50_archived_generation_only` section of the consolidated snapshot for archived saves. The fresh nano comparison can also be checked against the [paired task records](../results/nano-matched-archive.csv). The full-benchmark percentages come from the paper, not the 50-task archive subset.

## 2. Inspect the experiment implementation

The manuscript describes the experimental choices in prose. The exact source revisions are recorded here for reproducibility.

| Role | Source revision |
|---|---|
| Vibenix agent | [`9f5bac88d5e80166cbcfb9b0f24555110e845624`](https://github.com/infragov-project/vibenix/tree/9f5bac88d5e80166cbcfb9b0f24555110e845624) |
| NixBench data and reference evaluator | [`9caa6dec2d87c326ae3ec87e15b613edc3a4b353`](https://github.com/infragov-project/vibepkgs/tree/9caa6dec2d87c326ae3ec87e15b613edc3a4b353) |

| Area | Start here |
|---|---|
| Frozen sample and generation settings | [`protocol/`](../protocol/) and [`configs/`](../configs/). Model identifiers describe the recorded requests, not independently verified upstream weights. |
| Initial generation | [`run_sol_study.py`](../scripts/run_sol_study.py), [`run_sol_task.py`](../scripts/run_sol_task.py), [`run_luna_study.py`](../scripts/run_luna_study.py), and the Luna task runner [`run_luna_pilot.py`](../scripts/run_luna_pilot.py) |
| Harness repair and selected recovery | [`patch_recovery_harness.py`](../scripts/patch_recovery_harness.py), [`recovery_process.py`](../scripts/recovery_process.py), [`recovery_protocol.py`](../scripts/recovery_protocol.py), and [`run_recovery_study.py`](../scripts/run_recovery_study.py) |
| Nano original and budget follow-up | [`run_all50_study.py`](../scripts/run_all50_study.py), [`nano_chat_compat.py`](../scripts/nano_chat_compat.py), [`nano_budget_protocol.py`](../scripts/nano_budget_protocol.py), [`run_nano_budget_study.py`](../scripts/run_nano_budget_study.py), and [`nano_budget_accounting.py`](../scripts/nano_budget_accounting.py) |
| Reference-based validation | [`validate_luna_study.py`](../scripts/validate_luna_study.py), [`validate_nano_budget_study.py`](../scripts/validate_nano_budget_study.py), [`prepare_reference_task.py`](../scripts/prepare_reference_task.py), and [`run_pinned_validator_task.py`](../scripts/run_pinned_validator_task.py) |
| Recorded source changes | [`patches/`](../patches/); the helper modules copied into the Vibenix checkout are [`recovery_process.py`](../scripts/recovery_process.py) and [`nano_chat_compat.py`](../scripts/nano_chat_compat.py) |

The [Luna execution configuration](../configs/luna_execution.json) collects the recorded request, time limits, and Nix settings for the completed initial cohort. It documents the mid-cohort isolation change and is not a launcher.

The [Sol preflight configuration](../configs/sol62_study_preflight.json) records an earlier preparation stage for `sol62-remote-v1`. Its low-disk status and launch checks describe that stage, not the outcome of the run. The [cohort record](../results/cohorts.json) captures the completed generation run: 42 saved recipes, 3 generation failures, and 5 timeouts across 50 tasks. Validation was completed separately.

The public setup helper defaults to printing the source revisions and planned clone operations. To download the pinned public sources into the ignored `work/` directory, run `python -I scripts/setup_sources.py --execute`. This downloads source code but makes no model calls. A separate checkout at the pinned Vibenix revision is required for `patch_recovery_harness.py`; it refuses to patch the reference checkout in `work/vibenix`. The tool previews its changes unless `--execute` is provided. In this export it locates the preserved base patch under `patches/` rather than in the original run directory.

## 3. Test the exported code

These tests use synthetic inputs and do not call a model or build a real package:

```console
python -I tests/test_nix_cleanup_wait.py
python -I tests/test_bounded_ssh_retry.py
python -I tests/test_validator_observation.py
python -I tests/test_reference_preparation.py
python -I tests/test_nano_token_budget.py
python -I tests/test_nano_timeout_accounting.py
python -I tests/test_nano_budget_accounting.py
python -I tests/test_nano_budget_validation.py
```

The accounting test against the original local receipt is skipped when the private evidence is absent. The synthetic test still runs. `tests/test_recovery_harness.py` requires the pinned Vibenix checkout for fixture bytes; `tests/smoke_recovery_linux.py` requires Linux. The two Chat compatibility tests need the OpenAI, Pydantic AI, and HTTPX dependencies from the pinned agent environment and use mocked HTTP transport, not a real API. These are optional checks, not prerequisites for recomputing the tables.

## 4. Saved recipes and patch verification

The [recipe index](../recipes/index.csv) maps each of the 128 saved cohort/task pairs to the recorded `package.nix`. The save criterion was a resolved recipe file, a `save_package` event in the run record, and a zero process exit status. Timeout and infrastructure handling remain separate from that criterion. A recipe export does not imply a validation pass.

[Patch provenance](../patches/README.md) maps each cohort to its tracked diff against the pinned Vibenix source. The complete SHA-256 values are in [the patch manifest](../patches/SHA256SUMS). The separate Python helpers are not embedded in those diffs. The public source-preparation script uses paths relative to the checkout rather than the original host layout.

## 5. Limits of the public package

This package reproduces the reported outcome counts offline and documents the code used to generate and validate them. It is not a drop-in replay of the original host. The original runners expect deployment-specific paths, a compatible model route, Nix sandboxing and build identities, pinned historical Nixpkgs commits, and checks against complete run evidence. Loopback addresses in the recorded configurations were interfaces to a local bridge, not public provider URLs. The sanitized CSV does not replace the original receipts for a live runner. Do not bypass the integrity or safety checks to make an old launcher run on a new host.

For publication, credentials, private host management scripts, raw logs, full receipts, cache files, and local source checkouts are excluded. The manuscript reports the matched-task comparison and explains why the recovery, original, and higher-budget conditions must remain separate. Upstream Vibenix changes are accompanied by the [upstream AGPL license](../licenses/Vibenix-AGPL-3.0.md).
