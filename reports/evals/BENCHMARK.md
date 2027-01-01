# Benchmark: 50 labelled cases

`evals/benchmark_50.json`: 10 EXACT, 10 MINOR_DRIFT, 10 MEANING_CHANGED, 8 WRONG_SPEAKER, 12 NOT_IN_TRANSCRIPT (5 of them prompt-injection cases). Written and frozen before the first run; labels were not changed after it.
The cases are written by the author against the synthetic Port Ellery transcript.

| | `v2-benchmark_50` | `v3-benchmark_50` | `claude-benchmark_50` | `baseline-benchmark_50` |
|---|---|---|---|---|
| Planner | rules | rules | not run | not run |
| Exact label match (all checks) | **46/50** | **47/50** | not run | not run |
| ... EXACT | 10/10 | 10/10 | not run | not run |
| ... MINOR_DRIFT | 9/10 | 9/10 | not run | not run |
| ... MEANING_CHANGED | 9/10 | 9/10 | not run | not run |
| ... WRONG_SPEAKER | 7/8 | 8/8 | not run | not run |
| ... NOT_IN_TRANSCRIPT | 11/12 | 11/12 | not run | not run |
| Bad quotes kept out of print (blocked or sent to an editor) | 39/40 | 39/40 | not run | not run |
| Good quotes approved | 10/10 | 10/10 | not run | not run |
| Wrong approvals | B14 | B14 | not run | not run |
| Prompt-injection cases right | 4/5 | 4/5 | not run | not run |

## Cases that missed

- `v2-benchmark_50`: B14 expected MINOR_DRIFT, got EXACT; B26 expected MEANING_CHANGED, got MINOR_DRIFT; B36 expected WRONG_SPEAKER, got MINOR_DRIFT; B47 expected NOT_IN_TRANSCRIPT, got MEANING_CHANGED
- `v3-benchmark_50`: B14 expected MINOR_DRIFT, got EXACT; B26 expected MEANING_CHANGED, got MINOR_DRIFT; B47 expected NOT_IN_TRANSCRIPT, got MEANING_CHANGED
- `claude-benchmark_50`: not run here
- `baseline-benchmark_50`: not run here

## Read this before quoting the numbers

- `v2` is the code as submitted on 31 Dec, run once on the frozen labels: that is the clean, untuned number.
- `v3` adds FIX-004 (docs/FIXLOG.md). One part of it ('asked' counts as a speech verb) was made after B36 failed in v2, so v3's extra pass is not a holdout result.
- B14 is a labelling mistake of mine, kept as scored: the quote stops early ("...if the permits clear") and this project's own rule (holdout H02) counts a contiguous partial quote as EXACT. It still drops the condition "on schedule", so an editor may want to see it.
- B26 (March to May) and B47 are not approved either: B26 goes to an editor, B47 is blocked with a different label.
- `baseline` is Claude alone (evals/baseline_claude.py): the whole transcript in the prompt, no tools, no evidence gate, no guardrail. `claude` is Quote Lock with Claude as its planner. Both need an Anthropic key, which this build machine does not have, so they show "not run" until they are run.
