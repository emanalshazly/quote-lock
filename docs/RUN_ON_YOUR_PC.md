# Run the key-only parts on your own PC (Windows, PowerShell)

Three things could not run on the build machine, because they need your keys or sites it can't reach:
1. Future AGI cloud: traces and hosted evals in your Future AGI dashboard (`api.futureagi.com` is blocked there).
2. The Future AGI NLI faithfulness judge (the model download from Hugging Face is blocked there).
3. Claude: Quote Lock with Claude as the planner, and the Claude-alone baseline (no Anthropic key there).

Everything below is copy and paste. Run it in **PowerShell**, one block at a time. Keys are typed into this window only; they are not saved in any file. Nothing here reads a `.env` file, so set the keys with `$env:` as shown.

## 0. Set up once

Needs Python 3.11 or newer (`py --version`) and Git.

```powershell
git clone https://github.com/emanalshazly/quote-lock
cd quote-lock
py -m venv .venv
# if the next line says "running scripts is disabled", run:  Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -q
```

`pytest -q` should end with `26 passed`.

The one command a judge is most likely to run is also the one that survives being stopped:
`python -m quote_lock check --article ... --transcript ...` journals every decided quote to
`reports/journal/<task-id>.jsonl`. Stop it with Ctrl+C, run the same line again, and it prints
`Resuming task quote-lock-xxxxxxxxxxxx: N quote(s) already checked`, replays those and finishes the
rest with the same verdicts. Add `--fresh` to ignore the journal and check everything again.

## 1. Future AGI dashboard (traces + hosted evals)

Get the two keys from your Future AGI account (Settings, Keys). Then:

```powershell
$env:FI_API_KEY = "paste-your-api-key"
$env:FI_SECRET_KEY = "paste-your-secret-key"

# a full-article run: one trace with every tool call, the guardrail scan and the evidence gate
python -m quote_lock check --article data/article_draft.md --transcript data/transcript_port_ellery.jsonl

# the real-world case and the 10 required cases, with Future AGI's hosted judges added
python evals/run_evals.py --cases data/real/gore_cnn_1999/cases_real.json --tag fi-cloud-real --cloud-evals turing_flash
python evals/run_evals.py --cases evals/cases.json --tag fi-cloud-cases --cloud-evals turing_flash
```

What to check: each run prints `"trace_mode": "future-agi-cloud+local-file"`. If it says `local-file`, the keys were not set in this window.
The hosted judges are `groundedness` and `context_adherence` on `turing_flash`. They were wired in but never reached Future AGI from the build machine, so if one fails, the reason is written in `reports/evals/fi-cloud-*/eval_results.json` (look for `@turing_flash`), and the rest of the run still finishes.

In the dashboard, open **Observe**, project **quote-lock**. Traces can take a minute to appear.

## 2. NLI faithfulness judge

This installs PyTorch and downloads a model the first time (about 1 to 2 GB in total, so check your free disk space first).

```powershell
pip install "ai-evaluation[nli]"
python evals/run_evals.py --cases evals/cases.json --tag nli-cases --require-nli
python evals/run_evals.py --cases evals/benchmark_50.json --tag nli-benchmark_50 --require-nli
python evals/run_evals.py --cases data/real/gore_cnn_1999/cases_real.json --tag nli-real --require-nli
```

Each report (`reports/evals/nli-*/eval_report.md`) should say `Faithfulness judge: NLI model (cross-encoder/nli-deberta-v3-base)`. `--require-nli` stops the run if the model did not load, so a word-overlap run can't be mistaken for an NLI run.

## 3. Claude: Quote Lock with Claude vs Claude alone

This spends money on your Anthropic account. The planner run makes up to 8 Claude calls per case (50 cases), and the baseline makes 1 call per case. Check your usage page afterwards.

```powershell
$env:ANTHROPIC_API_KEY = "paste-your-anthropic-key"

# Quote Lock, Claude as the planner (tools + evidence gate + guardrail)
python evals/run_evals.py --cases evals/benchmark_50.json --tag claude-benchmark_50 --planner claude

# Claude alone: whole transcript in the prompt, no tools, no evidence gate, no guardrail
python evals/baseline_claude.py --cases evals/benchmark_50.json --tag baseline-benchmark_50

# one table with all four columns: rules v2, rules v3, Claude planner, Claude alone
python evals/benchmark_summary.py
```

The table is written to `reports/evals/BENCHMARK.md`. To see exactly what the baseline sends, without a call: `python evals/baseline_claude.py --show-prompt B46`.

## Screenshots to take

1. Future AGI **Observe**, project quote-lock: the list of traces after step 1.
2. One trace opened as a tree: the one from `python -m quote_lock check` (AGENT, CHAIN per quote, TOOL, GUARDRAIL, EVALUATOR spans).
3. The trace for real case **R03** (the accurate Gore quote approved, with line 4 cited) and for **C10** (the planted instruction quarantined).
4. The hosted eval results (`groundedness`, `context_adherence`) for the real case, in the dashboard if they show there, or in `reports/evals/fi-cloud-real/eval_report.md`.
5. `reports/evals/nli-benchmark_50/eval_report.md` showing the NLI judge line.
6. `reports/evals/BENCHMARK.md` after step 3 (open it in VS Code's preview or on GitHub).

To send results back to me, upload the new `reports/evals/*` folders and the screenshots here, and I'll add them to the README, the submission text and the video. Leave out any screenshot where a key is visible.
