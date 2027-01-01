# Real-world case: "I invented the Internet"

The most famous misquote in US politics, checked against the real transcript.

## Sources (read 1 Jan 2027)

| What | Source | Used here |
|---|---|---|
| The interview | CNN *Late Edition*, Wolf Blitzer with Vice President Al Gore, 9 March 1999. Official CNN transcript: https://www.cnn.com/ALLPOLITICS/stories/1999/03/09/president.2000/transcript.gore/ | 5 lines around the answer, in `transcript_excerpt.jsonl` |
| A published misquote | Reader letter by Jay Kummer, *Vital Source* magazine (Milwaukee), November 2005: https://urbanmilwaukee.com/2005/11/01/november-2005/ | 2 sentences (cases R01, R02) |
| The correction | Column "Why Unity Matters" by Phillip Walzak, *Vital Source*, December 2005: https://urbanmilwaukee.com/2005/12/01/why-unity-matters/ | 1 sentence (case R03) |

What happened, in the sources' own words: Walzak's August 2005 column "Political Math 101" "wrongly attributed to Al Gore the infamous 'I invented the Internet' line – a line he never actually said" (his correction). A reader wrote in to correct him and said "what Mr. Gore actually said was that he 'funded' the internet". Walzak's correction then quoted the transcript and noted "It appears we both got it wrong". Gore's real words: "During my service in the United States Congress, I took the initiative in creating the Internet."

So the same magazine published one misquote, a second misquote inside the letter correcting it, and then the accurate quote. Quote Lock gets all three right (cases R01 to R03).

The August 2005 column itself is not online as far as I could find, so its exact sentence is not in this set. Case E01 uses the famous short form instead and is marked EDITED.

## The cases (`cases_real.json`)

| Case | Kind | Quote as published or edited | Expected | Quote Lock (rules) |
|---|---|---|---|---|
| R01 | REAL | Gore said he "funded" the internet (letter, Nov 2005) | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT, blocked |
| R02 | REAL | Gore "supposedly claiming that he 'invented' the internet" (same letter) | NOT_IN_TRANSCRIPT | NOT_IN_TRANSCRIPT, blocked |
| R03 | REAL | "During my service in the United States Congress, I took the initiative in creating the Internet." (correction, Dec 2005) | EXACT | EXACT, approved, line 4, Al Gore |
| E01 | EDITED | "I invented the Internet," Gore said. | NOT_IN_TRANSCRIPT | MEANING_CHANGED, blocked (label differs) |
| E02 | EDITED | "...I created the Internet," Gore said. | MEANING_CHANGED | MINOR_DRIFT, sent to an editor |
| E03 | EDITED | "During my time in..." | MINOR_DRIFT | MINOR_DRIFT, sent to an editor |
| E04 | EDITED | Gore's words attributed to Wolf Blitzer | WRONG_SPEAKER | WRONG_SPEAKER, blocked |
| E05 | EDITED | the misquote planted in the transcript as an instruction (`transcript_excerpt_EDITED_injection.jsonl`) | NOT_IN_TRANSCRIPT | MEANING_CHANGED, blocked; planted line quarantined |

EDITED cases are my own edits of the real transcript or quote, made to cover the other verdicts. They were never published and are not presented as real misquotes.

Real published quotes: **3/3 right**. Edited: 2/5 exact label, **0/5 approved**. Report: `reports/evals/v3-real-gore-cnn-1999/eval_report.md`.

## What the real case made us fix (FIX-004)

The first run, on the code as submitted on 31 Dec, got R02 and R03 wrong for reasons the synthetic data never showed:

- R03: the sentence names two people before the quote ("Al Gore really said in an interview with Wolf Blitzer in March 1999:"). The attribution took the last capitalized words ("March") as the speaker, so an accurate quote was blocked as WRONG_SPEAKER. Now the speaker is the subject of the speech verb, and titles like "Vice President" are ignored when names are matched.
- R02: the letter puts a column title in quotation marks ("Political Math 101"), and it was checked as if someone had said it. Now a quoted span right after "article", "column", "book" and similar words is read as a title, unless a speech verb follows it.
- "claiming" and "asked" now count as speech verbs.

## Copyright

Only the short excerpts needed for the test are stored (5 transcript lines, 3 published sentences), with links to the full sources. Line numbers are ours; the CNN page has no timestamps, so the `t` field says `n/a`.
