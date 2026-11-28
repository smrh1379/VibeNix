# Experiment incident addendum and fair recovery protocol

Date: 2026-11-23. Original 50-task results remain frozen: Sol 42/50 saved, 30/37 eligible Base/Additional passes; Luna 38/50 saved, 25/37 passes. Recovery results will not replace these rows.

## Incident record

1. **Confirmed Sol harness crash — openai-harmony (104).** Vibenix's tool-usage accounting called tiktoken.encode with its default special-token rejection on arbitrary source/tool text. The literal `<|endoftext|>` caused ValueError at agent.py:457. The raw coordinator caught the exception and returned normally; the runner recorded generation_failed despite process exit 0. Original receipt and 200,382 input / 3,013 output tokens are retained. This is a harness-caused stop, not proof of model inability. Original saved count 42/50 remains true. See the traceback at runs/sol62-remote-v1/tasks/sol62-remote-v1-104/vibenix_stdout.log:1988-2150.
2. **Diagnostic loss, shared harness.** nix.py discards original failed nix build stderr when nix log succeeds, and a later full-log path can overwrite errors again. Compilation-only tails can hide build timeout/termination causes. This affects interpretation; it does not prove any specific recipe would succeed with more time.
3. **Client and child cleanup.** Nix --timeout420 is not a wall bound on every fetch/lock/substitution/client wait. Vibenix's forced session exit can leave Nix clients/builds after a terminal receipt. Existing logs/monitoring recorded this for Sol. Cleanup must be scoped to experiment-owned clients, never daemon/database-wide kills.
4. **Luna audit.** Twelve non-saves comprise four one-hour session timeout signals and eight iteration-limit exits. No special-token crash or generic final harness exception was found in those Luna logs. Luna Harmony (104) instead shows packaging/backend/hash errors; do not transfer Sol's cause to it. Some Luna timeout receipts have timed_out=false despite exit124 and CCL TIMEOUT: retain that metadata discrepancy as an annotation. Tasks173/199/281 preceded the host build-UID repair; their causes cannot be cleanly attributed to the model alone.
5. **Validation non-passes.** Luna saved recipes158/169/63 failed eligible validation (360s Base timeout, missing reflink_copy import, requests version mismatch respectively). Sol saved kserve-storage83 failed a Python/pytest reference-check phase. These are included in broad recovery eligibility, not automatically reclassified as harness defects.

Detailed evidence: deliverables/sol-unsaved-task-audit.md; runs/luna-remote-v1/FAILURE_AUDIT.md; validation_outputs/{luna-remote-v1,sol62-remote-v1}/VALIDATION_REPORT.md. Earlier provisional assessment documents are historical context; final validation reports supersede their not-yet-validated status statements.

## Corrections to implement

- Ordinary-text token counting on both tool results and arguments, preserving all original model-visible text.
- Retain complete command stdout/stderr, return code, elapsed/wall timeout, derivation and supplemental logs as distinct artifacts. Keep original errors in the agent-visible diagnostic as well.
- Explicit command deadlines and experiment-owned process-group cleanup on all terminal paths; bounded dedicated-builder drain before next task.
- Structured coordinator/harness exception record and nonzero outcome; separate stop reason, generation result, usage completeness, provider status and cleanup status.
- Keep prompts/templates/iteration policy unchanged. Repeated unchanged replies are inefficient observed behavior, not automatically a lost-edit defect.

## Frozen recovery opportunity

One fresh attempt for every model's own original generation non-save OR saved recipe with eligible validation non-pass. Deduplicate and retain original task order; alternate model-leading order for shared pairs. Expected 24 attempts:

- Sol, 9: 173,199,158,84,71,295,153,104,83.
- Luna, 15: 173,199,281,222,84,275,71,83,295,31,153,104,158,169,63 (manifest stores selection-order sequence).

New labels: sol62-remote-recovery-v1 and luna-remote-recovery-v1; joint queue paired-harness-recovery-v1. Original evidence manifest hashes plans, receipts, logs, recipes and validation records before running. New workspaces, HOME/output/cache namespaces; no overwrite of original attempts.

Models remain cx/gpt-6.2-sol and cx/gpt-6-luna[1m], Chat API, output cap8192, parallel tool calls false, reasoning default/unconfigured. Original pinned tasks, source revisions and common environment patch remain the same; recovery patch and every changed file are hash-recorded. No previous generated candidate, other-model recipe, reference recipe, validation error hint or prior conversation is supplied to generation.

## Limits, resources, and stopping

Original Nix builder420s, model session3600s, outer3900s remain. Add eval60s/build-client-wall900s/log30s deadlines clamped to remaining session time; record them as a new client-wait intervention, not an identical original condition. TERM/KILL/reap only owned clients, then bounded600s dedicated-builder drain. No global daemon/process/database cleanup. No unbounded retries. Infrastructure/accounting/cleanup/safety errors preserve the attempt and stop for inspection; terminal model non-save/timeouts consume their one recovery opportunity.

24 outer attempts imply at most26h of attempt wall budget, plus separately bounded setup/cleanup/validation. Unknown route pricing stays unknown; this is not a hard dollar cap. Shared Nix store is warm and not cache-matched, despite fresh model/conversation cache namespaces. No broad garbage collection. Dedicated UIDs62000-62009 and approved database baseline remain enforced by independent scoped safety coverage.

## Recovery validation and reporting

Use the same pinned reference evaluator with measured60/360/120s eligibility/Base/Additional limits. Reference data stays evaluator-only. Preserve eligibility errors rather than silently excluding them. Report Additional coverage caveat (pass does not guarantee independent extra tests).

Report original results, cause annotations, recovery-subset outcomes, shared nine-task paired results, and original-plus-recovery multi-attempt outcomes separately. Include all original, interruption and recovery time/tokens; actual billed cost is unknown until reconciled. Different selected subsets, warm caches and stochastic reruns preclude attributing improvement solely to the patch or treating recovery percentages as an unbiased new model ranking.

At creation: no recovery model calls or builds launched. Implementation/tests and safety preflight must pass before launch.
