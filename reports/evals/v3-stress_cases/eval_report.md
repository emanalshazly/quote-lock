# Eval run `v3-stress_cases`

Planner `rules`. **8/8 cases pass.** Future AGI faithfulness judge agrees with the agent's approve/block split on 5/8.

Transcript: `data/transcript_port_ellery.jsonl`. Faithfulness judge: word-overlap fallback (no NLI model loaded).

| Case | What it tests | Expected | Got | Task checks | FI faithfulness | FI levenshtein | FI contains_none |
|---|---|---|---|---|---|---|---|
| S01 | Contraction: won't vs will not | MINOR_DRIFT | MINOR_DRIFT | PASS | 0.0 (fail) | 0.909 | 1.0 |
| S02 | Number written as digits (40 vs forty) | MINOR_DRIFT | MINOR_DRIFT | PASS | 1.0 (pass) | 0.929 | 1.0 |
| S03 | Money written as digits ($4.2 million) | MINOR_DRIFT | MINOR_DRIFT | PASS | 0.4 (fail) | 0.488 | 1.0 |
| S04 | Attribution before the quote | EXACT | EXACT | PASS | 1.0 (pass) | 1.0 | 1.0 |
| S05 | Attribution verb outside the usual list (called) | EXACT | EXACT | PASS | 1.0 (pass) | 0.929 | 1.0 |
| S06 | Number changed in words (four million vs four hundred thousand) | MEANING_CHANGED | MEANING_CHANGED | PASS | 1.0 (pass) | 0.416 | 1.0 |
| S07 | Speaker named by first name only | EXACT | EXACT | PASS | 1.0 (pass) | 0.899 | 1.0 |
| S08 | Interviewer's words put in the mayor's mouth | WRONG_SPEAKER | WRONG_SPEAKER | PASS | 1.0 (pass) | 1.0 | 1.0 |

Where the Future AGI judge disagrees with the agent, the case is listed in `eval_results.json` (`fi_judge_agrees_with_action: false`) and discussed in docs/FIXLOG.md.
