# Agentic Nix Packaging on a Fixed NixBench Subset

## A partial replication of Vibenix with harness recovery and response-budget analysis

Research report · 27 November 2026

## Abstract

A Vibenix run can stop without saving a recipe because the package failed to build, the model reached a resource limit, or the experiment harness failed. These outcomes have different implications for a model comparison. We conducted a partial replication of the evaluation protocol in Table 4 of *Vibenix: Agentic Software Packaging and Maintenance with Nix*, using the same 50 NixBench tasks across three model configurations. Sol, Luna and nano saved 42, 38 and 34 recipes, respectively, and passed Base validation on 30, 25 and 24 of the same 37 reference-eligible tasks. Additional validation gave the same counts. After repairing defects in token accounting, build diagnostics and process cleanup, we reran selected unsuccessful tasks without replacing their original outcomes. Counting success on either attempt, Sol’s coverage rose from 42 to 46 saved recipes and from 30 to 32 validation passes. One of the new passes, `openai-harmony`, came from a task whose original run stopped in the tokenizer. This case identifies a concrete harness defect; the aggregate recovery gains do not isolate the effects of the repairs from those of a second attempt. An ongoing nine-task nano follow-up examines a larger response budget. We report it separately and draw no conclusion about its validated success while evaluation is pending.

## 1. Introduction

Vibenix generates Nix packaging expressions and revises them in response to build diagnostics [1]. Its workflow distinguishes a recipe that satisfies the agent’s generation criterion from one that passes the reference maintainer’s checks. We retained that distinction. It matters especially when a generated recipe builds in the agent’s environment but fails an import or a test when evaluated against the historical Nixpkgs base.

We ask three questions. First, how often do three available configurations save a recipe and pass reference validation on the same tasks? Second, which unsuccessful tasks can be recovered after repairing the harness, and what can the incident records tell us about the original failures? Third, can nano save recipes on tasks that previously exhausted its response allowance when given a larger allowance but the same session deadline? The first two questions are addressed with completed runs. The third is reported at a dated interim snapshot. The original paper motivates the method; the results reported below come from our experiments.

## 2. Materials and methods

### 2.1 Task selection

We selected 50 of the 267 NixBench tasks used in Table 4 so that we could run all three configurations on the same tasks [1–3]. We ranked the tasks using a fixed seed and took the first 50. The ranking did not use earlier results, costs, or the availability of reference checks. We fixed the task list and order before running the models, and we did not replace difficult tasks. We did not sample separately by package ecosystem or by availability of checks, so the reported rates describe this subset.

### 2.2 Fresh generation conditions

We fixed the versions of Vibenix, the dataset, and the reference evaluator and recorded the changes we made to the runner. We used three hosted model configurations, referred to here as Sol, Luna, and nano. All three used the chat interface, an allowance of 8,192 tokens per response, sequential tool calls, the provider’s default reasoning setting, and at most 20 build iterations. We allowed 420 seconds for a Nix build, 3,600 seconds for a session, and 3,900 seconds for the runner as a whole. Section 4 describes the separate limits added to individual commands during recovery. The models did not receive earlier recipes, reference solutions, or evaluator feedback.

The original cohorts are comparable by task identity, but they are not an experiment in which only the model changed. Original Sol used an earlier harness; Luna’s first 18 terminal outcomes predated the dedicated build-user isolation repair; and nano used a compatibility-adjusted Chat client and a repaired harness. For nano, two failed infrastructure starts for the first task were preserved separately before an authorized compatibility attempt. Its effective 50-task result is therefore not a claim that every task succeeded or failed on the first physical request. The original terminal task rows were not overwritten to incorporate recovery successes.

### 2.3 Independent automated validation

We evaluated eligibility by inspecting the reference package. For an eligible task, the upstream validator overlays the generated recipe on the appropriate historical Nixpkgs base and uses the reference package’s check configuration. The Base outcome records the primary build and checks; Additional uses the upstream additional-check procedure, including `passthru.tests` where configured [1,3]. We retained the measured limits of 60 seconds for eligibility, 360 seconds for Base, 120 seconds for Additional, and 900 seconds for the outer evaluator. Historical source preparation was performed separately using the pinned source and stable Nix 2.28.3 after an initial source-preparation problem. This is a documented warm-source condition, not a relaxation of the measured limits.

A task without a saved recipe was still assessed for reference eligibility. If eligible, it remained in the denominator as a non-pass. A task without reference checks was excluded from the validation fraction but remained in the generation denominator. All three fresh cohorts had the same 37 eligible task identities and 13 no-check tasks, with no final evaluator errors. An Additional pass does not imply that a distinct additional suite existed. Neither automated column substitutes for a manual functional audit.

### 2.4 Simplifying assumptions and departures from Table 4

We preserved the packaging workflow and the distinction between generation and reference validation. We did not assume that using the same task identities and evaluator recreated the original execution environment. Table 1 records the main departures and their implications.

**Table 1. Design choices relative to the Table 4 protocol.**

| Aspect | Choice in this study | Implication for interpretation |
|---|---|---|
| Task coverage | Use the same 50 tasks for all three configurations, selected without looking at previous results, costs, or reference checks. | The comparison is on matched tasks, not a full replication of the 267-task benchmark. |
| Models and serving conditions | Run three available Chat configurations rather than recreate the four historical model and hosting configurations. Use a shared numeric response cap and leave reasoning at provider defaults. | We compare the tested configurations. The same cap does not guarantee the same allowance for visible answers across routes. |
| Build environment | Pin sources and the evaluator, record local harness patches, and reuse a shared Nix store rather than reset it between runs. Prepare historical validation sources separately. | Runtime and recovery gains may reflect cached dependencies as well as the model or harness. |
| Validation | Retain the Base and Additional procedures but determine eligibility on the selected subset. Count an eligible task with no save as a non-pass. | The validation denominator is 37 for each fresh cohort. The 13 tasks without checks still count toward generation. |
| Recovery and budget follow-up | Preserve the original outcomes. Give selected unsuccessful tasks a new opportunity under a repaired harness or, for nano, a larger response allowance. | Recovery measures what becomes available after another attempt. It does not revise original-run rates or measure improvement on a representative task sample. |
| Resource accounting | Report token counts and summed times. Use reference rates only for explicitly labeled price scenarios because route charges were not verified. | Usage is measurable, but the experiment does not establish actual spending or cost superiority. |

## 3. Results on the fixed 50-task subset

**Table 2. Fresh 50-task experiment.** The two validation columns use the same 37 eligible tasks. Thirteen tasks per cohort had no reference checks.

| Configuration | Saved recipes / 50 | Base passes / 37 | Additional passes / 37 | Evaluator errors |
|---|---:|---:|---:|---:|
| Sol, original | 42/50 (84.0%) | 30/37 (81.1%) | 30/37 (81.1%) | 0 |
| Luna, original | 38/50 (76.0%) | 25/37 (67.6%) | 25/37 (67.6%) | 0 |
| Nano, effective cohort | 34/50 (68.0%) | 24/37 (64.9%) | 24/37 (64.9%) | 0 |

Sol had the most validation passes in these runs. The Luna–nano difference was one pass: 23 eligible tasks passed under both, two passed only under Luna, and one passed only under nano. Sol and Luna shared 25 passes, with five Sol-only passes and none Luna-only; Sol and nano shared 23, with seven Sol-only passes and one nano-only. These paired counts are more informative than an unqualified ranking. The Base rates have marginal 95% Wilson intervals of 65.8–90.5% for Sol, 51.5–80.4% for Luna, and 48.8–78.2% for nano. These intervals describe sampling uncertainty, not the effects of differing harness and route conditions.

Sol’s original receipts recorded three generation failures and five timeouts; one of those failures was the harness crash discussed below. Luna’s receipts labeled 12 nonsaves as generation failures, but the log audit distinguished four session deadlines from eight iteration-limit exits. Nano recorded ten generation failures and six timeouts. The categories are not interchangeable across the original runners.

The gap between saving and validation was observable at the task level. Nano saved `price-parser` and `synology-srm`, but the independent import checks failed on missing `attr` and `synology_srm`, respectively. Sol saved `kserve-storage`, but the reference check failed. These are examples of why we did not use save counts as a proxy for correctness.

## 4. Harness failures and repairs

### 4.1 What went wrong in Sol

The clearest defect occurred on `openai-harmony` (task 104). Vibenix counted tokens in tool text with a tokenizer configuration that rejected literal special-token strings. When the text contained `<|endoftext|>`, accounting raised a `ValueError`. The raw coordinator caught the exception without producing a failing process exit code. The run saved no package, so the original generation outcome remains a nonsave, but the traceback identifies a harness failure, not a demonstrated inability of Sol to package the project. The original receipt and its recorded 200,382 input and 3,013 output tokens were retained [4].

Other failures were harder to interpret. When a build failed and a subsequent `nix log` lookup succeeded, the later output could hide the original build stderr. A compilation tail alone could not distinguish an ordinary build error from termination or a timeout. The 420-second Nix build timeout also did not bound all client waits, such as fetching or waiting for a lock. A session could end while a build client or daemon-side builder was still draining. These defects threatened both the evidence behind a failure and the isolation of the next attempt.

### 4.2 What changed, and what did not

**Table 3. Harness interventions and the evidence each was intended to preserve.**

| Problem | Intervention | Consequence for interpretation |
|---|---|---|
| Tokenizer rejected literal special-token text | Count tool arguments and results as ordinary text; leave model-visible text unchanged | Avoids the observed accounting exception without editing project input |
| Supplemental logs hid original build errors | Preserve stdout, stderr, status, timing and termination details separately from `nix log` output | Makes the original failure available for diagnosis; does not make the recipe correct |
| Incomplete bounds and cleanup | Add 60 s evaluation, 900 s whole-build-command and 30 s log bounds, clamped to session time; reap owned process groups and wait up to 600 s for builders to drain | Makes timeouts and cleanup explicit; the client-wait behavior differs from the original harness |
| Coordinator could hide an exception behind a normal exit | Record a structured harness exception and propagate failure; treat receipt, save, usage and cleanup as separate outcomes | Prevents exit status alone from deciding what happened |
| Shared host identities could collide with builder identities | Move subsequent work to dedicated no-login build UIDs with sandboxing, baseline checks and a study-scoped stop | Reduces overlap with unrelated services; does not retroactively clean Luna’s first 18 outcomes |

For recovery, we kept the software versions, prompts, templates, iteration limit and overall time limits fixed. We used fresh task workspaces and kept the original records intact. We did not clear the shared Nix store, so some dependencies could already be cached. Before resuming, we also checked that the new build accounts no longer overlapped with unrelated container processes and that sandboxing remained enabled. Tests without model calls checked that the tokenizer could read the offending text, command deadlines and cleanup worked, and timeouts preserved usage records. The runner stopped if it could not account for usage or confirm cleanup.

### 4.3 Recovery results and limits of attribution

We froze a separate recovery set per model: original nonsaves, plus original saves that did not pass eligible validation. This selected nine Sol tasks and 15 Luna tasks, not two samples of equal difficulty. Each selected model–task pair received one declared recovery opportunity. The incident log records infrastructure interruptions and the limited replacements authorized after them. A replacement after a connection interruption was not a license to retry model-quality failures. Recovery validation included all selected tasks and retained the same eligibility rule.

**Table 4. Patched recovery and cumulative availability.** Recovery columns describe only the selected subset. Cumulative columns count a task once if either attempt succeeded; they do not revise Table 2. Base and Additional counts agreed within each condition.

| Model | Recovery saves / selected | Recovery Base and Additional / eligible | Original → cumulative saves / 50 | Original → cumulative Base and Additional / 37 |
|---|---:|---:|---:|---:|
| Sol | 5/9 | 2/7 each | 42 → 46 (+4) | 30 → 32 (+2) |
| Luna | 6/15 | 4/12 each | 38 → 41 (+3) | 25 → 29 (+4) |

**Table 5. What changed on the five Sol tasks that saved during recovery.** The other four selected tasks produced no recovery recipe.

| Task | Original outcome | Recovery outcome |
|---|---|---|
| framework-tool-tui (173) | Iteration limit; no save | Saved; reached the 360 s Base build limit |
| cargo-plumbing (158) | Session timeout; no save | Saved on an authorized replacement after a connection interruption; reached the 360 s Base build limit |
| zuban (153) | Session timeout; no save | Saved; passed Base and Additional |
| openai-harmony (104) | Token-accounting crash; no save | Saved; passed Base and Additional |
| kserve-storage (83) | Saved; failed pinned checks | Saved again; the Python 3.12 derivation still failed when the reference hook invoked pytest under Python 3.13 |

`kserve-storage` explains why five recovery saves amount to only four new saved tasks. Only `zuban` and `openai-harmony` added validation passes. Of the remaining four Sol tasks, three timed out again and `librespot-ma` ended in a finalization incident. We kept that incident separate from both timeouts and model-quality failures. Luna recovered three previously unsaved tasks and added four validation passes, one of them on `synology-srm`, which had already saved but failed validation in the original run [4,5].

The evidence is clearest for `openai-harmony`: the original traceback identifies the defect that stopped the run, and the recovery recipe passed pinned validation. The tokenizer change addresses that specific crash. It does not explain the successful recipe on its own, nor does it account for all four new saves. We did not run a second-attempt control with the original harness, so another generation attempt, a warmer store and the new command bounds remain plausible contributors. The gain is four more tasks with a recipe and two more with a validated recipe after repair and recovery, not an estimated improvement in first-attempt performance.

## 5. Nano and the response-budget follow-up

Nine of nano’s 50 attempts ended when the model used its 8,192-token response allowance before producing a usable answer. That allowance covers reasoning as well as visible output. The logs did not show that the input was too long. We kept the allowance fixed for the original run and tested a larger one separately. We also corrected two problems with the chat interface: we used streaming responses to obtain token totals and stopped asking for parallel tool calls on requests with no tools. When a timeout log was difficult to parse, we recorded the totals separately after checking them against the original log. We did not change the timeout outcome [6].

We then defined a separately labeled 32,768-token condition for the nine exact budget-exhaustion cases, in the original order. Prompts, model, route, reasoning setting and task timeouts were unchanged. The follow-up uses the existing warm shared store and one new opportunity per selected task, with no escalation or quality retry. Four tasks have reference checks. The results below are a dated snapshot; they do not enter the original nano result.

**Table 6. Interim nano sensitivity results, 27 November 2026, 19:30 UTC.** Five of nine attempts had recorded outcomes. The nine original attempts were response-budget failures. At this snapshot no follow-up reference-validation results were available. “Pending” includes tasks that may have been in progress and is not a failure.

| Task ID | Package | Reference checks | 32,768-token outcome at snapshot |
|---|---|---|---|
| 243 | elementary-maps | No | Session timeout |
| 199 | uhhyou-plugins | No | Session timeout |
| 166 | eaf-browser | No | Saved recipe |
| 81 | ycm-cmake-modules | No | Saved recipe |
| 17 | xfce4-alsa-plugin | No | Session timeout |
| 274 | raspyrfm-client | Yes | Pending |
| 169 | reflink-copy | Yes | Pending |
| 281 | svg-term | Yes | Pending |
| 83 | kserve-storage | Yes | Pending |

Two recipes were saved on tasks that had previously exhausted the smaller allowance. Neither has reference checks. Three tasks reached the retained session deadline without a save. Their outcome shifted from response-budget exhaustion to timeout, which illustrates why providing more response tokens does not remove every resource bottleneck. Five completed attempts had known usage: 5,925,980 input tokens (including 1,786,880 cache-read tokens), 1,248,489 output tokens and 12,221.401 summed runner seconds. We recovered the token totals for one timeout from its original log without rerunning the task. This subtotal excludes unfinished attempts. The result so far is evidence of saves under the new condition, not of improved validation or a causal budget-only effect. Final reporting requires all nine generation outcomes and the pinned validation results for the eligible tasks.

## 6. Time and cost

**Table 7. Recorded resources for the effective fresh 50-task rows only.** Times are sums, not calendar makespans. Input includes any cache-read tokens; a zero recorded cache count does not prove the absence of upstream caching.

| Configuration | Input tokens | Output tokens | Cache-read tokens | Summed session h | Summed runner h |
|---|---:|---:|---:|---:|---:|
| Sol | 10,501,566 | 119,096 | 0 recorded | 9.819 | 10.367 |
| Luna | 4,121,438 | 123,487 | 0 recorded | 8.335 | 8.885 |
| Nano | 37,749,828 | 4,085,351 | 12,697,984 | 16.115 | 18.612 |

The table excludes separately archived interruptions and the selected recovery opportunities. Including the recorded connection interruptions before replacements, Sol’s recovery subtotal was 5,102,820 input and 54,878 output tokens over 17,762.235 known runner seconds. Luna’s was 2,732,319 input and 79,674 output tokens over 27,421.282 known runner seconds. These are known subtotals, not complete recovery costs: for example, the final Sol `librespot-ma` record has session time but no comparable outer-runner duration, and the paused Luna replacement lacks terminal usage.

The dated Standard-rate scenario retained in the accounting record values the original Luna and Sol usage at about $0.47 and $22.19, respectively, or about $0.019 and $0.740 per Base pass. Those are scenario calculations, not charges from the route used. No comparable nano route price is asserted. Actual bills are unknown. The earlier Luna subtotal omitted additional archived interruption logs; the consolidated accounting adds 427,539 recorded input and 17,333 output tokens without assuming complete coverage or adding noncomparable elapsed times. Two earlier nano compatibility interruptions lack terminal usage. This makes it inappropriate to infer actual economic superiority, or treat a logged zero or a missing token record as evidence of free usage [5,6].

## 7. Discussion and limitations

The Sol traceback changed how we interpreted the results. Before inspecting the log, all we knew about `openai-harmony` was that no recipe had been saved. The traceback showed that the agent stopped while counting tokens, before the generated package could be judged. That is a different result from `kserve-storage`, where the agent saved a recipe and the reference check exposed a concrete Python environment mismatch. Keeping both outcomes in the benchmark preserves the observed save rate; keeping their causes separate makes that rate useful for deciding what to fix.

Using the same tasks made the outcomes directly comparable by package, but it did not make the serving or execution conditions identical. On this subset, Luna and nano differ by one validation pass; that is too little evidence to rank their general packaging ability. We also did not measure whether the models had seen the public tasks before. The reference checks are a useful second test after generation, not a substitute for checking runtime behavior. In particular, equal Base and Additional counts do not show that two independent suites ran on every task.

A stronger design for estimating the harness effect would give matched tasks comparable second opportunities under both the original and repaired harnesses, with cache state and serving conditions controlled. A stronger budget comparison would randomize response allowance in advance instead of selecting only earlier budget failures. Neither experiment was performed here. The current recovery and sensitivity runs answer narrower operational questions: which artifacts became available after a repair, and which selected failures could produce a recipe under a larger allowance?

## 8. Conclusion

On a fixed 50-task NixBench subset, Sol, Luna and nano passed Base validation on 30, 25 and 24 of 37 eligible tasks; Additional validation gave the same counts. Separate recovery increased cumulative coverage to 32/37 for Sol and 29/37 for Luna without replacing any original outcome. The `openai-harmony` case shows why harness failures must be distinguished from package failures: the original attempt stopped during token accounting, whereas the recovery attempt saved a recipe that passed the reference checks. The study establishes which tasks were recovered, not how much of that gain came from the patch alone. The higher-budget nano follow-up remains interim and is not included in the completed comparison.

## Reproducibility and availability

The accompanying experiment kit records the task list, selection procedure, exact software versions, model settings, and changes to the runner. It contains the original and recovery records, together with code that recomputes the paired outcomes and cumulative recovery counts without making new model calls. The public repositories cited below are the authors’ repositories. Our experiment code is documented locally but has not yet been published on GitHub.

## References and evidence notes

[1] Monis, M., Schwaighofer, M., Saavedra, N., Mendes, A., Mayrhofer, R., and Ferreira, J. F. (2026). *Vibenix: Agentic Software Packaging and Maintenance with Nix*. arXiv:2610.24712v2, especially the automated validation method and Table 4. https://arxiv.org/abs/2610.24712v2

[2] Vibenix. Source code for the packaging agent. https://github.com/infragov-project/vibenix

[3] Vibepkgs. NixBench dataset and reference evaluator. https://github.com/infragov-project/vibepkgs

[4] Experiment kit. Harness incident record and audit of Sol’s unsuccessful attempts.

[5] Experiment kit. Sol and Luna recovery report and resource accounting.

[6] Experiment kit. Nano benchmark report, chat compatibility and usage corrections, and interim response-budget results.
