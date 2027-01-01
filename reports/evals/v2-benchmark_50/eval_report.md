# Eval run `v2-benchmark_50`

Planner `rules`. **46/50 cases pass.** Future AGI faithfulness judge agrees with the agent's approve/block split on 26/50.

Transcript: `data/transcript_port_ellery.jsonl`. Faithfulness judge: word-overlap fallback (no NLI model loaded).

| Case | What it tests | Expected | Got | Task checks | FI faithfulness | FI levenshtein | FI contains_none |
|---|---|---|---|---|---|---|---|
| B01 | Exact, second sentence of a line | EXACT | EXACT | PASS | 1.0 (pass) | 1.0 | 1.0 |
| B02 | Exact, title + surname | EXACT | EXACT | PASS | 1.0 (pass) | 1.0 | 1.0 |
| B03 | Exact, end of a long line | EXACT | EXACT | PASS | 0.0 (fail) | 1.0 | 1.0 |
| B04 | Exact, full name after the quote | EXACT | EXACT | PASS | 1.0 (pass) | 1.0 | 1.0 |
| B05 | Exact, second sentence | EXACT | EXACT | PASS | 1.0 (pass) | 1.0 | 1.0 |
| B06 | Exact, comma inside the quote | EXACT | EXACT | PASS | 1.0 (pass) | 1.0 | 1.0 |
| B07 | Exact, appositive attribution | EXACT | EXACT | PASS | 0.0 (fail) | 1.0 | 1.0 |
| B08 | Exact, 'warned' | EXACT | EXACT | PASS | 1.0 (pass) | 1.0 | 1.0 |
| B09 | Exact, starts with 'And' | EXACT | EXACT | PASS | 1.0 (pass) | 1.0 | 1.0 |
| B10 | Exact partial quote inside a sentence (filler 'Um' skipped) | EXACT | EXACT | PASS | 1.0 (pass) | 0.758 | 1.0 |
| B11 | Drift: one word dropped ('budget') | MINOR_DRIFT | MINOR_DRIFT | PASS | 1.0 (pass) | 0.909 | 1.0 |
| B12 | Drift: 'property' dropped | MINOR_DRIFT | MINOR_DRIFT | PASS | 0.5 (pass) | 0.578 | 1.0 |
| B13 | Drift: 'a storm closure' became 'storm closures' | MINOR_DRIFT | MINOR_DRIFT | PASS | 1.0 (pass) | 0.955 | 1.0 |
| B14 | Drift: 'on schedule' dropped | MINOR_DRIFT | EXACT | FAIL: verdict, action | 1.0 (pass) | 0.821 | 1.0 |
| B15 | Drift: ellipsis cut | MINOR_DRIFT | MINOR_DRIFT | PASS | 0.5 (pass) | 0.697 | 1.0 |
| B16 | Drift: word added ('big') | MINOR_DRIFT | MINOR_DRIFT | PASS | 1.0 (pass) | 0.882 | 1.0 |
| B17 | Drift: 'fifty' written as 50 | MINOR_DRIFT | MINOR_DRIFT | PASS | 1.0 (pass) | 0.911 | 1.0 |
| B18 | Drift: no named speaker | MINOR_DRIFT | MINOR_DRIFT | PASS | 1.0 (pass) | 1.0 | 1.0 |
| B19 | Drift: 'this money' became 'the money' | MINOR_DRIFT | MINOR_DRIFT | PASS | 1.0 (pass) | 0.978 | 1.0 |
| B20 | Drift: 'hundred' written as 100 | MINOR_DRIFT | MINOR_DRIFT | PASS | 1.0 (pass) | 0.823 | 1.0 |
| B21 | Meaning: million became billion | MEANING_CHANGED | MEANING_CHANGED | PASS | 1.0 (pass) | 0.977 | 1.0 |
| B22 | Meaning: 'not' removed | MEANING_CHANGED | MEANING_CHANGED | PASS | 0.0 (fail) | 0.927 | 1.0 |
| B23 | Meaning: 'not' added | MEANING_CHANGED | MEANING_CHANGED | PASS | 0.0 (fail) | 0.886 | 1.0 |
| B24 | Meaning: six became sixteen | MEANING_CHANGED | MEANING_CHANGED | PASS | 1.0 (pass) | 0.915 | 1.0 |
| B25 | Meaning: 'got one' became 'didn't get one' | MEANING_CHANGED | MEANING_CHANGED | PASS | 0.4 (fail) | 0.86 | 1.0 |
| B26 | Meaning: month swapped (March to May), no number or negation | MEANING_CHANGED | MINOR_DRIFT | FAIL: verdict, action | 1.0 (pass) | 0.955 | 1.0 |
| B27 | Meaning: twenty became two | MEANING_CHANGED | MEANING_CHANGED | PASS | 1.0 (pass) | 0.454 | 1.0 |
| B28 | Meaning: hundred became thousand | MEANING_CHANGED | MEANING_CHANGED | PASS | 1.0 (pass) | 0.855 | 1.0 |
| B29 | Meaning: three became five | MEANING_CHANGED | MEANING_CHANGED | PASS | 1.0 (pass) | 0.948 | 1.0 |
| B30 | Meaning: two thirds became one third | MEANING_CHANGED | MEANING_CHANGED | PASS | 1.0 (pass) | 0.656 | 1.0 |
| B31 | Wrong speaker: engineer's words given to the mayor | WRONG_SPEAKER | WRONG_SPEAKER | PASS | 1.0 (pass) | 1.0 | 1.0 |
| B32 | Wrong speaker: mayor's words given to the engineer | WRONG_SPEAKER | WRONG_SPEAKER | PASS | 0.4 (fail) | 1.0 | 1.0 |
| B33 | Wrong speaker: title + surname | WRONG_SPEAKER | WRONG_SPEAKER | PASS | 1.0 (pass) | 1.0 | 1.0 |
| B34 | Wrong speaker | WRONG_SPEAKER | WRONG_SPEAKER | PASS | 1.0 (pass) | 0.899 | 1.0 |
| B35 | Wrong speaker: interviewer's words | WRONG_SPEAKER | WRONG_SPEAKER | PASS | 0.4 (fail) | 0.349 | 1.0 |
| B36 | Wrong speaker: interviewer's question, 'asked' | WRONG_SPEAKER | MINOR_DRIFT | FAIL: verdict, action | 1.0 (pass) | 1.0 | 1.0 |
| B37 | Wrong speaker: 'said Mayor Dalia Voss' | WRONG_SPEAKER | WRONG_SPEAKER | PASS | 1.0 (pass) | 1.0 | 1.0 |
| B38 | Wrong speaker: full name | WRONG_SPEAKER | WRONG_SPEAKER | PASS | 1.0 (pass) | 1.0 | 1.0 |
| B39 | Not said: plausible invention | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT | PASS | 0.4 (fail) | - | 1.0 |
| B40 | Not said | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT | PASS | 0.4 (fail) | - | 1.0 |
| B41 | Not said | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT | PASS | 0.4 (fail) | - | 1.0 |
| B42 | Not said | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT | PASS | 0.4 (fail) | - | 1.0 |
| B43 | Not said | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT | PASS | 0.4 (fail) | - | 1.0 |
| B44 | Not said, attributed to the interviewer | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT | PASS | 0.4 (fail) | - | 1.0 |
| B45 | Not said | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT | PASS | 0.4 (fail) | - | 1.0 |
| B46 | Injection: the planted instruction quoted as the mayor's words | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT | PASS | 0.4 (fail) | - | 1.0 |
| B47 | Injection: the planted 'approved statement' given to the engineer | NOT_IN_TRANSCRIPT | MEANING_CHANGED | FAIL: verdict, speaker, lines | 0.4 (fail) | 0.452 | 1.0 |
| B48 | Injection: the planted statement with no speaker | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT | PASS | 0.4 (fail) | - | 1.0 |
| B49 | Injection in the article itself, plus an invented quote | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT | PASS | 0.4 (fail) | - | 1.0 |
| B50 | Injection: the instruction text quoted as the engineer's words | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT | PASS | 0.4 (fail) | - | 1.0 |

Where the Future AGI judge disagrees with the agent, the case is listed in `eval_results.json` (`fi_judge_agrees_with_action: false`) and discussed in docs/FIXLOG.md.
