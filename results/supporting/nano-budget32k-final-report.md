# GPT-5-nano response-budget follow-up

Generation finished on 27 November 2026 at 22:53 UTC. Reference-based validation finished at 22:56 UTC.

## Study design

We gave nine tasks that exhausted the 8,192-token response allowance one new attempt each at 32,768 tokens per response. The allowance covers reasoning and visible output; it does not change the input context window. The requested model, Chat streaming interface, prompts, provider-default reasoning setting, and build, session, and runner time limits stayed the same. The 20-build-iteration ceiling also stayed the same. The follow-up used the warm shared Nix store. No completed task was retried, and the original 50-task results remain unchanged.

## Results

**Three of nine tasks saved recipes. One of the four reference-eligible tasks passed Base and Additional validation.** The third save, `kserve-storage`, passed both checks. The other two saves had no reference checks. Three attempts timed out and three reached the build-iteration limit without saving.

| Task | Package | Generation at 32,768 tokens | Base | Additional |
|---:|---|---|---|---|
| 243 | elementary-maps | Session timeout | No reference checks | No reference checks |
| 199 | uhhyou-plugins | Session timeout | No reference checks | No reference checks |
| 166 | eaf-browser | Saved | No reference checks | No reference checks |
| 81 | ycm-cmake-modules | Saved | No reference checks | No reference checks |
| 17 | xfce4-alsa-plugin | Session timeout | No reference checks | No reference checks |
| 274 | raspyrfm-client | Iteration limit; no save | Fail | Fail |
| 169 | reflink-copy | Iteration limit; no save | Fail | Fail |
| 281 | svg-term | Iteration limit; no save | Fail | Fail |
| 83 | kserve-storage | Saved | Pass | Pass |

The pinned evaluator processed all nine tasks, with no evaluator errors or eligibility mismatches. The three eligible non-passes had no saved recipe to check; they are not failures of tests on saved packages. The equal Base and Additional counts do not prove that two independent test suites ran.

| Measure on the same nine tasks | Original 8,192-token attempts | 32,768-token follow-up |
|---|---:|---:|
| Saved recipes | 0/9 | 3/9 |
| Base passes among eligible tasks | 0/4 | 1/4 |
| Additional passes among eligible tasks | 0/4 | 1/4 |
| Input tokens | 5,670,821 | 15,359,637 |
| Cache-read tokens, included in input | 1,894,912 | 4,842,752 |
| Output tokens | 820,487 | 2,674,631 |
| Summed runner time (s) | 11,444.700 | 24,333.231 |

The follow-up used 2.13 times the summed runner time of the original nine attempts. Its session times sum to 22,672.388 seconds and its measured evaluator times to 121.963 seconds. The evaluator total excludes source preparation and orchestration. None of these sums is a calendar makespan. Actual provider billing is unknown.

## Accounting and interpretation

All nine follow-up attempts have known terminal usage and confirmed cleanup. The queue briefly stopped after `uhhyou-plugins` timed out because interleaved log lines prevented the normal parser from reading the terminal token totals. We verified and recorded those totals separately against the unchanged original receipt and log, then continued to the next task. [The accounting note](nano-budget32k-task199-accounting-amendment.md) documents the correction. The validator was checked against the generation receipts and accounting annotation, and the final safety record showed an inactive runner with no remaining builders or reported safety issues. The protected original evidence verified unchanged.

The larger allowance made a validated recipe available for one previously unsuccessful task. It did not remove the session and iteration limits, which ended six attempts. This was a follow-up on earlier failures rather than a randomized budget comparison: another generation attempt and a warmer store could also contribute to the gains. The original nano result remains **34/50 saves and 24/37 passes on each validation measure**.

[Task-level accounting and evidence checks](nano-budget32k-final-accounting.json) accompany this report.
