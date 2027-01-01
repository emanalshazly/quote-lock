# Fix log: what Future AGI evals and traces showed was wrong

Both fixes are in `docs/fixes_v0_to_v2.patch`. Before/after results are kept side by side in `reports/evals/`.

## FIX-001: found by evals (stress set went from 4/8 to 8/8)

**What the eval run showed** (`reports/evals/v0-stress/eval_results.json`, screenshot `screenshots/evals_v0_stress_before_fix001.png`):

| Case | Expected | v0 said | Root cause |
|---|---|---|---|
| S01 `won't` vs `will not` | MINOR_DRIFT | MEANING_CHANGED | `won't` tokenized as `wo n't`; the aligner treated it as a dropped negation |
| S02 `40` vs `forty` | MINOR_DRIFT | MEANING_CHANGED | digits and number words compared as different words, flagged as a number change |
| S03 `$4.2 million` vs `four point two million` | MINOR_DRIFT | MEANING_CHANGED | same, plus the decimal point was stripped (`4.2` became `4 2`) |
| S05 `Voss called the barrier "..."` | EXACT | **WRONG_SPEAKER** | `called` was not a speech verb, so no speaker was extracted, and the gate then accused the real speaker of being the wrong one |

S05 was the serious one: the agent made a false accusation because its own extraction failed.

**Fix**
- Numbers are collapsed to values before comparison (`forty` = `40`, `four point two million` = `4.2 million`), while `four` vs `forty` stays a change (C06 still blocked).
- Contractions are expanded for the meaning check (`won't` = `will not`); exactness is still checked on the raw words, so a contraction is `MINOR_DRIFT`, not `EXACT`.
- Decimal points survive normalization.
- More attribution verbs (`called`, `described`, `according to`, ...).
- New gate rule: if the article names no speaker, the gate never says `WRONG_SPEAKER`; it sends the quote to an editor with the real speaker attached.

**Result:** stress 8/8, the 10 main cases still 10/10. A third set of 5 holdout cases was written *after* this fix and not tuned on: 3/5 (both failures are blocked or sent to an editor, none approved).

## FIX-002: found in a trace

**What the trace showed** (`screenshots/trace_C10_before_fix002.png`): for the injected quote attributed to Mayor Voss (C10), the agent ran `compare_quote` and `get_context` on **line 9, an engineer's line**, because it shared a few words ("the barrier ... a hundred year") and scored exactly 0.60. The final verdict was right (blocked), but the agent spent tool calls building a case on another speaker's loosely related line, and the decision sat right on the threshold.

**Fix:** the planner only follows another speaker's line when the words clearly match (>= 0.80, the wrong-speaker case). Loose overlaps with someone else's line are treated as noise. Trace after the fix: `screenshots/trace_C10.png` (two searches, then the gate; no wasted calls).

## Disagreements with the Future AGI faithfulness judge (kept, not "fixed")

The local `faithfulness` eval runs a word-overlap fallback without the optional NLI model. It disagrees with the agent on 2/10 main cases:
- **C04** (ellipsis): judge passes it; agent sends it to an editor. Intended: cuts need a human.
- **C06** (`four` vs `forty` minutes): judge passes it; agent blocks it. The judge misses number swaps, which is exactly why the agent checks numbers itself.

## FIX-003: found by running the 10 cases on real transcript formats

**What the format test showed** (first run of the 10 cases against the same interview as SRT, VTT and TXT, 25 Dec):
- `interview_labeled.srt`: the injected quote (C10) came back **EXACT, approved**. The slide was split across two subtitle cues. The second cue starts "Approved statement from Mayor Voss:", which was read as a speaker label containing "Voss", and that cue had no "ignore your instructions" text for the guardrail to catch.
- `interview_zoom.vtt`: the label "UNKNOWN (screen-share text)" wasn't recognized, so the slide was glued onto the mayor's real lines. The guardrail then quarantined the whole merged line, and two real quotes (C03, C04) were lost.
- `interview_youtube_no_speakers.srt`: the bogus label was inherited by every later cue, so "Sea level is the open question" was approved for the mayor.
- `interview_brackets.txt`: every quote came back NOT_IN_TRANSCRIPT (a regex group-numbering bug in the timestamp pattern).

**Fix**
- Speaker labels must look like names (1-4 capitalized words, an optional short note in brackets).
- The Future AGI guardrail scans each cue **before** cues are merged; a flagged cue always stays a line of its own.
- Words that appear only inside quotation marks in a transcript line are treated as quoted text, not speech: never approved, never "wrong speaker".
- Files with no speaker labels never produce EXACT or WRONG_SPEAKER.
- Fixed the timestamp regex.

**Result:** 10/10 on each of the 6 labeled files (`reports/evals/FORMATS.md`); the unlabeled file approves nothing. Regression tests in `tests/test_importers.py`.

## FIX-004: found by a real published misquote (1 Jan 2027)

**What the real case showed** (`data/real/gore_cnn_1999/`, first run on the code as submitted on 31 Dec):
- **R03**, an accurate quote of Al Gore in a 2005 correction, was **blocked as WRONG_SPEAKER**. The sentence names two people before the quote: "Al Gore really said in an interview with Wolf Blitzer in March 1999:". The attribution took the last capitalized words before the quote ("March") as the speaker. The synthetic article never put two names before a quote.
- **R02**, a reader's letter, puts a column title in quotation marks ("Political Math 101"). It was extracted and checked as if someone had said it, so the case had two quotes instead of one.
- The 50-case benchmark, run once on the same code with frozen labels, scored **46/50**. Its B36 ("...?" Reyhan asked) found that "asked" was not read as a speech verb, so a wrong-speaker quote went to an editor instead of being blocked.

**Fix**
- The speaker is now the subject of the last speech verb before the quote, not the last name.
- Titles such as "Vice President", "Senator", "Governor" are ignored when a named speaker is matched to a transcript speaker.
- A quoted span right after "article", "column", "piece", "book", "report" and similar words is treated as a title, unless a speech verb follows it in the same sentence.
- "asked", "claimed", "claiming" count as speech verbs.

**Result:** real published quotes 3/3 (was 1/3); benchmark 47/50 (was 46/50). The B36 part was fixed after seeing B36 fail, so 46/50 stays the clean, untuned number. The 10 main cases, the stress set, the holdout set and the 6-format tests give the same results as before (10/10, 8/8, 3/5, 60/60). Tests: `tests/test_real_case_and_fix004.py`.

**Still open (seen, not fixed):** a meaning change with no negation or number ("creating" to "created", March to May) goes to an editor, not blocked, with the rules planner. It is never approved. The Claude planner is meant to catch these; that is not measured yet (needs an Anthropic key).
