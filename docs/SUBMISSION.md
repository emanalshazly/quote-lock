# Submission pack: Future AGI Hacks (Geek Room x Future AGI)

Deadline (extended by the organizers' 1 Jan email): 15 Jan 2027, 11:59 PM IST (9:29 PM Istanbul). Round 1 (mentoring and elimination) 16–17 Jan; final 23 Jan. A submitted project can be improved until the deadline.

## Form fields (ready to paste)

- **Problem statement:** 05 Research and knowledge work
- **Track:** 01 Best agent for a real job. Omega: `omega/run.mjs` runs each quote as a journaled step of an Omega durable task, so a run stopped halfway finishes when it is run again (README, "Omega" section).
- **Project name:** Quote Lock
- **One-line pitch:** An agent that checks every quote in an article against the interview transcript and refuses to approve anything a real line doesn't support.
- **Problem:** Misquotes put words in real people's mouths. AI drafting tools make it easy to paraphrase inside quotation marks. Editors check quotes by hand, if at all.
- **Stack:** Python 3.11+, Future AGI Omega (`@future-agi/omega-core` durable task journal, Node.js 22.18+), Anthropic Claude (`claude-opus-5-5`, tool use, optional), Future AGI traceAI (`fi-instrumentation-otel`, `traceAI-anthropic`), Future AGI `ai-evaluation` (evals + guardrail scanners), OpenTelemetry.
- **How it avoids hallucinating:** paste `docs/HALLUCINATION.md`.
- **Future AGI screenshots:** `docs/screenshots/trace_C10.png`, `trace_C07.png`, `evals_v2_cases.png`, plus the before/after pair for the +10 bonus: `evals_v0_stress_before_fix001.png` with `evals_v2_stress_cases.png`, and `trace_C10_before_fix002.png` with `trace_C10.png`. Explanation in `docs/FIXLOG.md`.
- **Real-world proof:** `data/real/gore_cnn_1999/`: the "I invented the Internet" misquote checked against CNN's official 9 March 1999 transcript. Two misquotes published in 2005 blocked, the accurate quote approved with its line.
- **Benchmark:** `reports/evals/BENCHMARK.md`: 50 labelled cases, 46/50 as submitted (47/50 after FIX-004), 39/40 bad quotes kept out of print. Claude-alone baseline: script ready, not run yet (needs a key).
- **Demo video:** record from `docs/DEMO_SCRIPT.md` (2:40).

## Bonus (+10) evidence, mapped to the guide's three asks

1. Full-run trace: `reports/demo/traces/*.html`, `docs/screenshots/trace_C10.png`
2. Evals on a small test set with scores: `reports/evals/v2-cases/eval_report.md` and `evals_v2_cases.png`
3. One thing fixed because a trace or eval showed it was wrong: FIX-001 (evals) and FIX-002 (trace) in `docs/FIXLOG.md`

## Before you push the public repo

- Push only this folder. It holds no keys; `.env` is git-ignored. Nothing from the paid Agensi Quote Lock skill is in it (all code and data written fresh for this repo).
- `reports/demo/` holds one full-article run and its trace (committed as the full-run trace for the bonus).
- License: MIT, in `LICENSE`, copyright 2027 Iman El-Shazly. Anyone may reuse the code with attribution.

## Not verified yet

- A live run with Claude as the planner, and the Claude-alone baseline on the 50-case benchmark (need `ANTHROPIC_API_KEY`). The planner loop and the baseline scorer are tested with scripted fake clients only. Commands: `docs/RUN_ON_YOUR_PC.md`.
- Sending traces to the Future AGI cloud dashboard (needs `FI_API_KEY` and `FI_SECRET_KEY`; the cloud asks for a work email). Local tracing and local evals ran here with no key. The hosted Future AGI judges (`--cloud-evals turing_flash`) are wired in; from the build machine `api.futureagi.com` was unreachable, so they have never returned a score. Commands: `docs/RUN_ON_YOUR_PC.md`.
- A fresh install on your own computer (tested here on Linux, Python 3.13).
- The web page in a real browser. Its buttons and results were tested with a scripted browser (jsdom) against the running server, not by eye.
- The NLI faithfulness judge (`pip install "ai-evaluation[nli]"` downloads a model from Hugging Face, which this build machine can't reach).
- Real exports from Zoom, Otter or YouTube. The sample files are the synthetic interview converted to those formats.
