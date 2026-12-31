"""Local web demo: paste or upload an article and a transcript, see every quote checked.

    python -m quote_lock.web            # then open http://127.0.0.1:8765
    python -m quote_lock.web --port 9000 --planner claude

Standard library only. Binds to 127.0.0.1 (your computer only). Every run is traced
like the CLI; editor decisions on grey quotes are recorded as human.approval spans.
"""
from __future__ import annotations

import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .agent import QuoteLockAgent
from .importers import load_any
from .report import to_markdown
from .tracing import attrs

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "web"
LOCK = threading.Lock()
STATE: dict = {"planner": "auto", "agents": {}}


def _agent(planner: str, run_id: str) -> QuoteLockAgent:
    return QuoteLockAgent(None, planner=planner, trace_file=OUT / "traces" / f"{run_id}.jsonl")


def check(payload: dict) -> dict:
    article = (payload.get("article") or "").strip()
    transcript = (payload.get("transcript") or "").strip()
    if not article or not transcript:
        raise ValueError("Paste both an article and a transcript.")
    tr = load_any(text=transcript, fmt=payload.get("format") or "auto",
                  name=payload.get("transcript_name") or "pasted transcript")
    run_id = time.strftime("web-%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}"
    with LOCK:  # one run at a time: the trace file exporter is shared
        agent = _agent(payload.get("planner") or STATE["planner"], run_id)
        rep = agent.run(article, run_id=run_id, transcript=tr)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{run_id}.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    (OUT / f"{run_id}.md").write_text(to_markdown(rep), encoding="utf-8")
    rep["transcript_lines"] = len(tr.lines)
    return rep


def review(payload: dict) -> dict:
    run_id, qid, decision = payload["run_id"], payload["quote_id"], payload["decision"]
    if decision not in ("APPROVED_BY_EDITOR", "REJECTED_BY_EDITOR", "REPLACE_WITH_EXACT_WORDS"):
        raise ValueError("unknown decision")
    path = OUT / f"{run_id}.json"
    rep = json.loads(path.read_text(encoding="utf-8"))
    row = next(r for r in rep["quotes"] if r["quote_id"] == qid)
    if row["action"] != "HUMAN_REVIEW":
        raise ValueError("Only quotes sent to an editor can be decided here.")
    row["review"] = {"status": decision, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    path.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    with LOCK:
        agent = _agent(rep["planner"], run_id + "-review")
        with agent.tracer.start_as_current_span("human.approval", attributes=attrs(
                "CHAIN", {"run_id": run_id, "quote_id": qid}, decision)):
            pass
        agent.provider.force_flush()
    return {"ok": True, "quote_id": qid, "status": decision}


def _trace_page(run_id: str) -> str:
    import importlib.util
    spec = importlib.util.spec_from_file_location("trace_view", ROOT / "tools" / "trace_view.py")
    tv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tv)
    import re
    if not re.fullmatch(r"web-[0-9-]+(?:-review)?", run_id):
        raise FileNotFoundError(run_id)
    p = OUT / "traces" / f"{run_id}.jsonl"
    if not p.exists():
        raise FileNotFoundError(run_id)
    return tv.to_html(tv.tree(tv.load(p)), f"Quote Lock trace: {run_id}")


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: str | bytes, ctype: str = "application/json"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):  # quieter console
        pass

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            page = (ROOT / "quote_lock" / "web_page.html").read_text(encoding="utf-8")
            sample_article = (ROOT / "data" / "article_draft.md").read_text(encoding="utf-8")
            sample_tr = (ROOT / "data" / "samples" / "interview_labeled.srt").read_text(encoding="utf-8")
            page = page.replace("__SAMPLE__", json.dumps({"article": sample_article, "transcript": sample_tr,
                                                          "planner": STATE["planner"]}))
            return self._send(200, page, "text/html")
        if self.path.startswith("/trace/"):
            try:
                return self._send(200, _trace_page(self.path.split("/trace/", 1)[1]), "text/html")
            except FileNotFoundError:
                return self._send(404, "trace not found", "text/plain")
        self._send(404, "not found", "text/plain")

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n > 5_000_000:
                raise ValueError("Input too large (5 MB max).")
            payload = json.loads(self.rfile.read(n) or b"{}")
            if self.path == "/api/check":
                return self._send(200, json.dumps(check(payload), ensure_ascii=False))
            if self.path == "/api/review":
                return self._send(200, json.dumps(review(payload)))
            self._send(404, json.dumps({"error": "not found"}))
        except Exception as e:  # show the reason in the page, keep the server up
            self._send(400, json.dumps({"error": str(e)}))


def main():
    ap = argparse.ArgumentParser(prog="quote_lock.web")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--planner", choices=["auto", "rules", "claude"], default="auto")
    a = ap.parse_args()
    STATE["planner"] = a.planner
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print(f"Quote Lock demo on http://127.0.0.1:{a.port}  (planner: {a.planner}; Ctrl+C to stop)")
    srv.serve_forever()


if __name__ == "__main__":
    main()
