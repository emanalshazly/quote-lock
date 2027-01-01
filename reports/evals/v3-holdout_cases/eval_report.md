# Eval run `v3-holdout_cases`

Planner `rules`. **3/5 cases pass.** Future AGI faithfulness judge agrees with the agent's approve/block split on 3/5.

Transcript: `data/transcript_port_ellery.jsonl`. Faithfulness judge: word-overlap fallback (no NLI model loaded).

| Case | What it tests | Expected | Got | Task checks | FI faithfulness | FI levenshtein | FI contains_none |
|---|---|---|---|---|---|---|---|
| H01 | Two speakers spliced into one quote | MEANING_CHANGED | NOT_IN_TRANSCRIPT | FAIL: verdict, speaker, lines | 0.4 (fail) | - | 1.0 |
| H02 | Short partial quote, exact | EXACT | EXACT | PASS | 1.0 (pass) | 0.527 | 1.0 |
| H03 | Tense changed (is -> was) | MINOR_DRIFT | MINOR_DRIFT | PASS | 1.0 (pass) | 0.919 | 1.0 |
| H04 | Attribution with 'according to' | EXACT | EXACT | PASS | 1.0 (pass) | 0.25 | 1.0 |
| H05 | Antonym swap with no negation word (open -> closed) | MEANING_CHANGED | MINOR_DRIFT | FAIL: verdict, action | 1.0 (pass) | 0.942 | 1.0 |

Where the Future AGI judge disagrees with the agent, the case is listed in `eval_results.json` (`fi_judge_agrees_with_action: false`) and discussed in docs/FIXLOG.md.
