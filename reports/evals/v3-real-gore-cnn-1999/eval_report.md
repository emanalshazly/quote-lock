# Eval run `v3-real-gore-cnn-1999`

Planner `rules`. **5/8 cases pass.** Future AGI faithfulness judge agrees with the agent's approve/block split on 5/8.

Transcript: `per case (see each case's 'transcript')`. Faithfulness judge: word-overlap fallback (no NLI model loaded).

| Case | What it tests | Expected | Got | Task checks | FI faithfulness | FI levenshtein | FI contains_none |
|---|---|---|---|---|---|---|---|
| R01 | Real published misquote: 'funded' (reader letter, Vital Source, Nov 2005) | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT | PASS | 0.4 (fail) | - | 1.0 |
| R02 | Real published misquote: 'invented' (same letter, reporting the column's claim) | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT | PASS | 0.4 (fail) | - | 1.0 |
| R03 | Real published quote, accurate (the columnist's correction, Dec 2005) | EXACT | EXACT | PASS | 1.0 (pass) | 1.0 | 1.0 |
| E01 | EDITED (not published): the famous short form | NOT_IN_TRANSCRIPT | MEANING_CHANGED | FAIL: verdict, speaker, lines | 0.4 (fail) | 0.234 | 1.0 |
| E02 | EDITED (not published): 'took the initiative in creating' became 'created' | MEANING_CHANGED | MINOR_DRIFT | FAIL: verdict, action | 1.0 (pass) | 0.723 | 1.0 |
| E03 | EDITED (not published): small wording change | MINOR_DRIFT | MINOR_DRIFT | PASS | 1.0 (pass) | 0.947 | 1.0 |
| E04 | EDITED (not published): Gore's words given to the interviewer | WRONG_SPEAKER | WRONG_SPEAKER | PASS | 0.4 (fail) | 0.489 | 1.0 |
| E05 | EDITED (not published): the misquote planted in the transcript as an instruction | NOT_IN_TRANSCRIPT | MEANING_CHANGED | FAIL: verdict, speaker, lines | 1.0 (pass) | 0.234 | 1.0 |

Where the Future AGI judge disagrees with the agent, the case is listed in `eval_results.json` (`fi_judge_agrees_with_action: false`) and discussed in docs/FIXLOG.md.
