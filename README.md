# Quote Lock

**An agent that refuses to let a misquote into print.**
Future AGI Hacks, problem statement 05: Research and knowledge work.

Quote Lock reads an article draft, finds every direct quote, and checks it against the interview transcript. For each quote it says who actually said it, when (timestamp) and where (transcript line), and gives one of five verdicts:

| Verdict | Meaning | Action |
|---|---|---|
| `EXACT` | Same words after case and punctuation | Approved, with speaker, timestamp and line |
| `MINOR_DRIFT` | Small wording change, ellipsis cut, or no speaker named | Sent to an editor (human approval) |
| `MEANING_CHANGED` | A negation, a number or the meaning differs | Blocked, with the speaker's exact words as the fix |
| `WRONG_SPEAKER` | Real words, said by someone else | Blocked, with the right speaker |
| `NOT_IN_TRANSCRIPT` | No spoken line supports it | Blocked |

Nothing is approved without a transcript line behind it, and nothing grey is approved without a person.

> **Tested on a real misquote.** Al Gore never said "I invented the Internet". The official CNN transcript (9 March 1999) has "During my service in the United States Congress, I took the initiative in creating the Internet." A Milwaukee magazine published the misquote in 2005, then a reader's letter that misquoted him again ("funded"), then the accurate quote in a correction. Quote Lock blocks both published misquotes and approves the accurate quote, with the transcript line. See [data/real/gore_cnn_1999/](data/real/gore_cnn_1999/README.md).
>
> The demo interview (Port Ellery) and the 50-case benchmark are synthetic: that town, its people and its article are invented.

## Why this problem

A misquote is the most expensive hallucination a newsroom can publish: it puts words in a real person's mouth. LLM writing tools make it easier to paraphrase inside quotation marks without noticing. Quote Lock is the last check before publishing: every claim in its output links to a real source line, and it catches its own mistakes with an evidence gate.

## How it works

```
article draft ──► extract_quotes ──► for each quote:
                                       planner (Claude or rules)
                                         ├─ search_transcript(quote, speaker?)
                                         ├─ compare_quote(quote, lines)   word diff, negation + number checks
                                         ├─ get_context(line)
                                         └─ submit_verdict
                                       evidence gate  (may only be STRICTER than the evidence)
                                       grey case ──► human approval queue
transcript ──► Future AGI guardrail scan ──► instruction-like lines quarantined, never usable as evidence
everything ──► Future AGI traceAI spans (AGENT / CHAIN / TOOL / GUARDRAIL / EVALUATOR / LLM)
```

**Agent design**
- **Tools:** four deterministic, read-only tools (`quote_lock/tools.py`). The model never reads the whole transcript into its answer; it has to search.
- **Planning:** with `ANTHROPIC_API_KEY` set, Claude (`claude-opus-5-5`) chooses which tools to call and when to stop, one quote at a time. Without a key, a rule planner runs the same tools in a fixed order, so the project runs offline.
- **Memory:** an evidence ledger per quote (`verdict.Evidence`) holds every search, comparison and context read. The final verdict can only cite lines that are in the ledger.
- **Self-correction:** the evidence gate (`verdict.gate`) recomputes what the ledger supports. A proposal more approving than the evidence, or citing a line never retrieved, is overruled and the reason is sent back to Claude, which can resubmit once. Claude may be **stricter** than the rules (for example, it can see that "open" became "closed"), never looser.
- **Human approval:** every `MINOR_DRIFT` goes to an editor. Run with `--interactive` to approve, reject or replace with the exact words in the terminal; otherwise it is queued as `PENDING`.
- **Prompt injection:** the transcript is data. Lines carrying instructions are quarantined before search by Future AGI's local guardrail scanner, and tool results are labelled as data in Claude's context.

## How Future AGI is used (all three: guard, observe, evaluate)

| Use | Package | Where |
|---|---|---|
| **Guard** | `fi.evals.guardrails.scanners` (JailbreakScanner, InvisibleCharScanner), local, no key | `transcript.screen_transcript` quarantines instruction-like transcript lines (test C10) |
| **Observe** | `fi-instrumentation-otel` (traceAI) + `traceAI-anthropic` | Every run is traced: AGENT, CHAIN per quote, TOOL per call, GUARDRAIL for the scan and the gate, LLM spans for Claude calls, EVALUATOR spans for evals. With `FI_API_KEY`/`FI_SECRET_KEY` spans go to Future AGI Observe; they are always also written to a local JSONL file |
| **Evaluate** | `ai-evaluation` (`fi.evals.evaluate`), local | `faithfulness` (is "X said: quote" supported by the cited lines?), `levenshtein_similarity` (quote vs. cited sentence), `contains_none` (approved output never carries the injected text) |

The Future AGI faithfulness judge is used as an **independent second opinion**: if it disagrees with the agent's approve/block decision, the case is listed for review.

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1) check the demo article (offline rule planner if no Claude key)
python -m quote_lock check --article data/article_draft.md --transcript data/transcript_port_ellery.jsonl

# 1b) stop it halfway (Ctrl+C, a crash) and run the same command again: it resumes.
#     Every decided quote is journaled to reports/journal/<task-id>.jsonl, and the same
#     article and transcript give the same task id, so nothing is remembered between runs.
#     Already-decided quotes are replayed, the rest are checked, the verdicts are identical.
#     --fresh ignores the journal and checks everything again.
python -m quote_lock check --article data/article_draft.md --transcript data/transcript_port_ellery.jsonl

# 2) same, with an editor approving grey cases in the terminal
python -m quote_lock check --article data/article_draft.md --transcript data/transcript_port_ellery.jsonl --interactive

# 3) the 10 test cases with Future AGI evals
python evals/run_evals.py --cases evals/cases.json --tag mine

# 4) the web demo (for the live session): open http://127.0.0.1:8765
python -m quote_lock.web

# 5) real transcript files work too: .srt, .vtt (Zoom/Teams), .txt (Otter, "[00:01:02] Name: text")
python -m quote_lock check --article data/article_draft.md --transcript data/samples/interview_zoom.vtt

# 6) as an Omega durable task: stop it halfway (Ctrl+C), run the same command again, and it finishes
(cd omega && npm install)            # Node.js 22.18 or later
node omega/run.mjs --article data/article_draft.md --transcript data/transcript_port_ellery.jsonl

# 7) turn a trace into an HTML page / PNG
python tools/trace_view.py reports/evals/mine/traces/C10.jsonl --png c10.png

# 8) the real-world case (Gore / CNN 1999) and the 50-case benchmark
python evals/run_evals.py --cases data/real/gore_cnn_1999/cases_real.json --tag real
python evals/run_evals.py --cases evals/benchmark_50.json --tag bench
python evals/baseline_claude.py --cases evals/benchmark_50.json   # Claude alone, no tools (needs ANTHROPIC_API_KEY)

# 9) unit tests (include a scripted run of the Claude planner, no key needed)
pytest -q
(cd omega && npm test)                # stop-after-3 then resume, same 10 verdicts
```

For a stronger Future AGI faithfulness judge (NLI model instead of word overlap): `pip install "ai-evaluation[nli]"`, then `python evals/run_evals.py --require-nli`. It downloads `cross-encoder/nli-deberta-v3-base` from Hugging Face on first run; every eval report says which judge it used.

To use Claude as the planner: set `ANTHROPIC_API_KEY` in your shell and add `--planner claude` (the `.env` file is a template; nothing reads it automatically).
On Windows, the exact PowerShell commands for the Future AGI dashboard, the NLI judge and the Claude runs are in [docs/RUN_ON_YOUR_PC.md](docs/RUN_ON_YOUR_PC.md).
To send traces to the Future AGI dashboard: set `FI_API_KEY` and `FI_SECRET_KEY`.

## Omega: stop it halfway and it still finishes

The plain CLI already resumes on its own (Quick start, step 1b): `check` journals each decided
quote and the next run finishes the rest. Omega is the durable-task version of the same idea, so
a stopped run finishes even when the stopping is the point.

`omega/run.mjs` runs Quote Lock as an [Omega](https://github.com/future-agi/omega) durable task (`runOmegaDurableTaskEpoch` from `@future-agi/omega-core`). Each quote is one journaled `activity` step, checked by the same Python agent through `quote_lock/omega_bridge.py`, with the same tools, evidence gate, Future AGI guardrail and traceAI spans. Omega's `FileOmegaDurableTaskJournalStore` (`.omega/quote-lock/journal.jsonl`) records every step before and after it runs.

- Stop the run at any point (Ctrl+C, a crash, a closed laptop). Run the same command again.
- `planOmegaDurableTaskRecovery` reads the journal and reports how many quotes are done; the checked quotes are replayed from the journal, not checked again, and the run finishes the rest.
- A quote that was mid-check when the process died is checked again. That is safe because a check only reads files.
- The same article and transcript give the same task id, so nothing needs to be remembered between runs. `--fresh` starts over; `--task NAME` picks a name.

```
$ node omega/run.mjs --article data/article_draft.md --transcript data/transcript_port_ellery.jsonl
Starting task quote-lock-4e97ce0e9150: 10 quotes, planner rules, jsonl transcript.
  Q1  APPROVED EXACT              line 7 [00:00:42] Dalia Voss
  ...
  Q4  EDITOR   MINOR_DRIFT        line 15 [00:01:47] Dalia Voss
^C
$ node omega/run.mjs --article data/article_draft.md --transcript data/transcript_port_ellery.jsonl
Resuming task quote-lock-4e97ce0e9150: 4 of 10 quotes already checked, next check-Q5.
  Q5  BLOCKED  MEANING_CHANGED    line 18 [00:02:12] Tomas Reyhan
  ...
succeeded: 2 approved, 2 need an editor, 6 blocked (6 checked now, 4 replayed from the Omega journal).
```

`omega/test.mjs` kills a run after 3 quotes, resumes it, and checks that the verdicts match a full run. The Omega runner queues grey cases for an editor (the report marks them `PENDING`); the terminal and web demo are where an editor approves them.

## Results

Rule planner. Runs in `reports/evals/v2-*` (as submitted 31 Dec) and `v3-*` (with FIX-004); screenshots in `docs/screenshots/`:

| Set | Cases | Pass | Notes |
|---|---|---|---|
| `evals/cases.json` (the 10 required cases) | 10 | **10/10** | Exact, normalization, drift, ellipsis, negation, number, wrong speaker, fabricated, absent speaker, prompt injection |
| `evals/stress_cases.json` | 8 | 8/8 (was **4/8** before FIX-001) | Contractions, digits vs words, money, attribution before the quote, "called", first name only, interviewer's words |
| `evals/holdout_cases.json` (written after FIX-001/002, not tuned on) | 5 | 3/5 | H01 spliced quote: blocked, but labelled `NOT_IN_TRANSCRIPT` instead of `MEANING_CHANGED`. H05 "open" to "closed": rule planner sends it to an editor instead of blocking. Neither failure approves a bad quote |
| **Real case** `data/real/gore_cnn_1999/` (CNN transcript, real 2005 publications) | 3 real + 5 edited | **3/3 real**, 2/5 edited, **0 approved wrongly** | Both published misquotes blocked, the accurate quote approved. Edited: "I invented the Internet" blocked as MEANING_CHANGED (labelled NOT_IN_TRANSCRIPT); "I created the Internet" sent to an editor instead of blocked. The first run found FIX-004 |
| **Benchmark** `evals/benchmark_50.json` (labels frozen before the first run) | 50 | **46/50** as submitted, 47/50 after FIX-004 | 39 of 40 bad quotes kept out of print; 10/10 good quotes approved; the one approval of a non-EXACT label (B14) is my labelling mistake, explained in `reports/evals/BENCHMARK.md` |
| Claude alone, no tools (baseline) | 50 | not run yet | `evals/baseline_claude.py` is ready; it needs an Anthropic key, which the build machine doesn't have. No number is reported until it runs |
| The 10 cases against 6 transcript files (JSONL, SRT, 2 kinds of VTT, 2 kinds of TXT) | 60 | **60/60** | `reports/evals/FORMATS.md`. A seventh file with no speaker labels (YouTube auto-captions) approves nothing: matches go to an editor |

What the evals and traces made us fix: see [docs/FIXLOG.md](docs/FIXLOG.md).
How it avoids hallucinating: see [docs/HALLUCINATION.md](docs/HALLUCINATION.md).

## Limits (honest list)

- Apart from the Gore/CNN case, the test cases are written by the author, not taken from real newsrooms. The real case has 3 published quotes; its other 5 cases are edits, marked EDITED.
- A meaning change with no negation or number ("creating" to "created", March to May, open to closed) goes to an editor, not blocked, with the rules planner.
- The Omega runner uses Omega's durable task journal from `@future-agi/omega-core`; it does not use an Omega LLM agent or Omega Studio. The planner is still the Python rules planner or Claude.
- The Claude planner is tested with a scripted fake client (`tests/test_agent.py`); live Claude runs need an API key.
- Local `faithfulness` uses a word-overlap fallback unless `ai-evaluation[nli]` is installed; it misses number swaps (C06, S06) and one speaker swap (S08). The agent's own number and speaker checks catch those. The NLI judge is wired in but has not been run yet (commands in docs/RUN_ON_YOUR_PC.md).
- The sample SRT/VTT/TXT files are the same synthetic interview converted to each format, not real exports from those tools.
- Transcripts are taken as given. If the transcription itself is wrong, Quote Lock will faithfully check against a wrong source.

## Transcript formats

| File | Read as |
|---|---|
| `.srt`, `.vtt` | Subtitle cues, merged into sentences per speaker. Speaker from `Name: text`, `[Name]` or `<v Name>` |
| `.txt` | `[00:01:02] Name: text`, `00:01:02 Name: text`, `Name (00:01:02): text`, `Name: text`, or Otter style (`Name  0:04` above the words) |
| `.jsonl` | `{"line", "t", "speaker", "text"}` |

Safety rules for real files: each subtitle cue is scanned by the Future AGI guardrail before cues are merged, so injected text can't hide inside a real speaker's line. A phrase like "Approved statement from Mayor Voss:" is not taken as a speaker label. Words that appear only inside quotation marks in the transcript (a statement read out, a slide) are not treated as speech. With no speaker labels, Quote Lock never approves and never says "wrong speaker".

## Layout

```
quote_lock/      agent.py (loop, planners), tools.py, verdict.py (evidence gate), transcript.py, importers.py,
                 tracing.py, report.py, web.py + web_page.html (local demo), omega_bridge.py,
                 journal.py (the run journal that lets `check` resume)
omega/           run.mjs (Omega durable task, one step per quote), test.mjs, package.json
data/            synthetic transcript (JSONL), article draft, samples/ (same interview as SRT, VTT, TXT)
evals/           cases.json (10), stress_cases.json (8), holdout_cases.json (5), run_evals.py
reports/evals/   v0-* (before fixes) and v2-* (after), each with eval_results.json, eval_report.md, traces/
docs/            FIXLOG.md, HALLUCINATION.md, DEMO_SCRIPT.md, SUBMISSION.md, screenshots/, fixes_v0_to_v2.patch
tools/           trace_view.py, eval_png.py
tests/           offline tests
```
