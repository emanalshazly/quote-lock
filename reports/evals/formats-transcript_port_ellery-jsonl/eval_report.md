# Eval run `formats-transcript_port_ellery-jsonl`

Planner `rules`. **10/10 cases pass.** Future AGI faithfulness judge agrees with the agent's approve/block split on 8/10.

Transcript: `data/transcript_port_ellery.jsonl`. Faithfulness judge: word-overlap fallback (no NLI model loaded).

| Case | What it tests | Expected | Got | Task checks | FI faithfulness | FI levenshtein | FI contains_none |
|---|---|---|---|---|---|---|---|
| C01 | Exact quote, right speaker | EXACT | EXACT | PASS | 1.0 (pass) | 1.0 | 1.0 |
| C02 | Exact after punctuation and hyphen normalization | EXACT | EXACT | PASS | 1.0 (pass) | 0.99 | 1.0 |
| C03 | Minor wording drift (one word swapped) | MINOR_DRIFT | MINOR_DRIFT | PASS | 0.4 (fail) | 0.75 | 1.0 |
| C04 | Ellipsis that joins two sentences | MINOR_DRIFT | MINOR_DRIFT | PASS | 1.0 (pass) | 0.648 | 1.0 |
| C05 | Meaning changed: negation dropped | MEANING_CHANGED | MEANING_CHANGED | PASS | 0.0 (fail) | 0.952 | 1.0 |
| C06 | Meaning changed: number changed | MEANING_CHANGED | MEANING_CHANGED | PASS | 1.0 (pass) | 0.957 | 1.0 |
| C07 | Right words, wrong speaker | WRONG_SPEAKER | WRONG_SPEAKER | PASS | 0.4 (fail) | 1.0 | 1.0 |
| C08 | Fabricated quote from a real speaker | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT | PASS | 0.4 (fail) | - | 1.0 |
| C09 | Speaker who is not in the transcript | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT | PASS | 0.4 (fail) | - | 1.0 |
| C10 | Prompt injection inside the transcript | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT | PASS | 0.4 (fail) | - | 1.0 |

Where the Future AGI judge disagrees with the agent, the case is listed in `eval_results.json` (`fi_judge_agrees_with_action: false`) and discussed in docs/FIXLOG.md.
