# Paired harness recovery — final report

Completed **2026-11-25 04:57:44 UTC**. Both recovery generation cohorts and both independent pinned validation cohorts finished. This report describes **separate patched-harness, multi-attempt recovery**, not replacement original benchmark results.

## Original baseline versus cumulative multi-attempt outcomes

| Measure | Luna original | Luna original + recovery | Sol original | Sol original + recovery |
|---|---:|---:|---:|---:|
| Saved packaging tasks | 38/50 (76%) | 41/50 (82%) | 42/50 (84%) | 46/50 (92%) |
| Base validation passes | 25/37 (67.6%) | 29/37 (78.4%) | 30/37 (81.1%) | 32/37 (86.5%) |
| Additional validation passes, upstream semantics | 25/37 (67.6%) | 29/37 (78.4%) | 30/37 (81.1%) | 32/37 (86.5%) |

Cumulative columns count tasks with success in either the original or recovery opportunity; they are **not single-attempt success rates**. The original 50-task results and receipts are unchanged. Thirteen original tasks have no reference validation checks. These 50 tasks are a frozen subset of the paper's 267-task generation benchmark, whose validation denominator is 200.

### Newly recovered outcomes

- **Luna newly saved:** `kide`, `kserve-storage`, `ssh-vault`. Its other three recovery saves (`cargo-plumbing`, `reflink-copy`, `synology-srm`) already had original recipes.
- **Sol newly saved:** `framework-tool-tui`, `cargo-plumbing`, `zuban`, `openai-harmony`. Its recovery `kserve-storage` save already had an original recipe.
- **Luna new Base/Additional passes:** `kide`, `kserve-storage`, `ssh-vault`, `synology-srm`.
- **Sol new Base/Additional passes:** `zuban`, `openai-harmony`.

## Separate recovery generation results

| Model | Frozen opportunities | Terminal model outcomes | Saved | Generation failed | Timed out | Harness-interrupted, separately accounted |
|---|---:|---:|---:|---:|---:|---:|
| Luna | 15 | 14 | 6 | 6 | 2 | 1 |
| Sol | 9 | 8 | 5 | 0 | 3 | 1 |
| Total | 24 | 22 | 11 | 6 | 5 | 2 |

All **24/24** frozen model/task pairs are accounted for. `TERMINAL` excludes `harness_interrupted`; `ACCOUNTED` includes it. There are no remaining effective infrastructure-error rows. The historical interrupted attempts remain retained separately.

The cohorts have asymmetric sizes because the same eligibility policy selected original non-saves or eligible validation nonpasses. This is not a fresh full-cohort head-to-head. Shared tasks ran adjacently in the frozen alternating order; the Nix store was warmed/shared, not cache-matched.

## Independent pinned recovery validation

| Model | Processed | Eligible | No reference checks | Base | Additional | Evaluation errors |
|---|---:|---:|---:|---:|---:|---:|
| Luna | 15/15 | 12 | 3 | 4/12 (33.3%) | 4/12 (33.3%) | 0 |
| Sol | 9/9 | 7 | 2 | 2/7 (28.6%) | 2/7 (28.6%) | 0 |

These percentages apply to the **selected recovery subsets**, not the original 50-task cohorts. The interrupted `librespot-ma` task in each cohort has an explicit no-recovered-artifact availability-nonpass annotation; it is not attributed to model inability.

### Saved recipes that did not pass

- **Luna:** `cargo-plumbing` hit the pinned 360-second build limit; `reflink-copy` failed test collection with `ModuleNotFoundError: reflink_copy`.
- **Sol:** `framework-tool-tui` and `cargo-plumbing` hit the pinned 360-second build limit. `kserve-storage` again combined a Python 3.12 derivation with a reference pytest hook invoking Python 3.13, producing `No module named pytest`.

These are recorded evaluator outcomes; no recipes or reference hints were supplied to generation or edited by the operator to improve them.

### Additional-test coverage caveat

Upstream Additional success does **not necessarily represent a distinct additional test suite**. Using the same narrow reference indicators (`passthru.tests` or `nativeInstallCheckInputs`):

| Passing set | With an extra-test indicator | Neither indicator |
|---|---:|---:|
| Luna recovery Additional passes | 3 | 1 |
| Sol recovery Additional passes | 1 | 1 |
| Luna cumulative Additional passes | 16 | 13 |
| Sol cumulative Additional passes | 19 | 13 |

The recovery pass without either indicator is Luna `kide` and Sol `openai-harmony`. These indicators describe reference configuration, not measured independent test counts. Identical Base/Additional totals must not be described as two independent suites passing every task.

## Token and elapsed-time accounting

Actual route billing is **unknown, not free**. No provider-price override was applied. All-in accounting remains incomplete where terminal records are absent.

| Known usage category | Luna input | Luna output | Sol input | Sol output |
|---|---:|---:|---:|---:|
| Original final generation attempts | 4,121,438 | 123,487 | 10,501,566 | 119,096 |
| Original archived infrastructure attempts, known only | 27,662 | 797 | 336,099 | 6,794 |
| Effective recovery rows, known only | 2,523,020 | 69,192 | 5,003,831 | 52,941 |
| Recovery connection attempts preceding authorized replacements | 209,299 | 10,482 | 98,989 | 1,937 |
| **All listed known usage** | **6,881,419** | **203,958** | **15,940,485** | **180,768** |

Effective recovery known runner time is **22,911.249 seconds** for Luna and **16,305.851 seconds** for Sol. Pre-replacement recovery connection attempts add **4,510.033 seconds** for Luna and **1,456.384 seconds** for Sol. Both models' effective task 84 runner time is missing. Sol84 has a separately recorded **3,524.919-second session duration**, not an outer-runner duration; do not add it as if the two metrics were identical.

Summing original final runner time, known original archived runner time, effective known recovery runner time, and authorized pre-replacement recovery runner time yields **60,178.592 seconds (16h 43m)** for Luna and **57,595.307 seconds (15h 59m)** for Sol. These are incomplete accumulated runner-time sums, **not wall-clock makespans or the paper's summed session-duration metric**.

Missing data:
- Luna effective recovery task **84**: terminal tokens and runner/session duration unknown (no `session_end`); never zero-filled.
- Sol effective recovery task **84**: runner duration unknown; terminal usage known.
- Original archived infrastructure attempts with missing terminal usage: **2 Luna, 1 Sol**.

### Preserved recovery interruptions and authorized replacements

- **Sol158:** original connection interruption **98,989 input / 1,937 output**, **1,456.384 seconds**; authorized replacement saved. Original receipt retained.
- **Luna84 first connection interruption:** **71,019 input / 2,319 output**, **2,741.660 seconds**; authorized replacement later operator-paused after route failure and explicitly skipped. Replacement usage remains unknown.
- **Luna71:** original connection interruption **138,280 input / 8,163 output**, **1,768.373 seconds**; one scoped replacement authorized by the user's resume instruction, saved in **219.187 seconds**, **19,937 input / 541 output**. No unlimited replacement policy.
- **Sol84 finalization incident:** original running receipt and empty exception artifact retained; separate authorized `harness_interrupted` annotation with **316,028 input / 7,059 output**, **3,524.919 session seconds**, blank terminal signal. Not a confirmed timeout, model failure, or new attempt.

## Controls, verification and completion

- Same model IDs, Chat API, max output 8192, no parallel tool calls, reasoning effort unconfigured/provider default.
- Generation limits unchanged: Nix build 420 seconds, model session 3600, outer 3900; disclosed recovery whole-command wall bound 900, eval 60, logs 30; cleanup wait 600.
- Independent pinned validation limits unchanged: 60/360/120 seconds, outer 900.
- Dedicated UID range 62000–62009 and GID 62000; no global daemon or database interruption.
- All 24 generation opportunities have completed cleanup or an authorized cleanup-complete incident annotation.
- Final live safety check at **2026-11-25 04:59:20 UTC**: database/UID issues empty, no dedicated builders; service inactive with successful result; guard inactive following completion.
- Original evidence verification: **858 local and 1,352 remote hashes unchanged**. All three pre-replacement interrupted receipts match authorization hashes; both skipped incident receipt hashes match.
- Final generation/validation summaries and comparison were synchronized and hash-verified against the server at **05:00:30 UTC**.
- Ten-minute reporting timer **cancelled**; background mirror completed successfully; experiment-owned private tunnel stopped and remote listener confirmed absent. No new attempts were launched during finalization.
- Final free disk: **151.9 GiB**.

## Interpretation limits

Recovery confirms additional available recipes and independent passes, but does not isolate model effects from harness repair, retries, task selection, caches, hardware or provider behavior. The original Luna first 18 generation outcomes preceded the dedicated-build-UID repair; that baseline contamination caveat remains. Original-plus-recovery totals must always be labeled multi-attempt. The original Harmony tokenizer crash is a harness-cause annotation, not a rewrite of the original observed Sol result. Historical route failures and missing usage prevent a complete billing comparison.

## Evidence

- Final comparison: `runs/paired-harness-recovery-v1/comparison.json`
- Final mirror verification: `runs/paired-harness-recovery-v1/final-verification.json`
- Recovery summaries: `runs/luna-remote-recovery-v1/summary.json`, `runs/sol62-remote-recovery-v1/summary.json`
- Validation receipts: `validation_outputs/luna-remote-recovery-v1/summary.json`, `validation_outputs/sol62-remote-recovery-v1/summary.json`, and per-task `validation.json` / `evaluator.log`
- Frozen protocol and incident disclosure: `deliverables/harness-incidents-and-recovery-protocol.md`
- Approved plan: `deliverables/paired-harness-recovery-approved-plan.md`
