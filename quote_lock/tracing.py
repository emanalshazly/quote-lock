"""Future AGI traceAI setup.

- Always writes every span to a local JSONL file (no account needed), which
  tools/trace_view.py turns into an HTML trace you can screenshot.
- If FI_API_KEY and FI_SECRET_KEY are set, spans ALSO go to Future AGI's
  Observe dashboard through the normal traceAI exporter.
- If ANTHROPIC_API_KEY is set, Claude calls are auto-instrumented as LLM spans
  by traceai-anthropic.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult

_PROVIDER = None
_TRACER = None
_FILE_EXPORTER = None


class JsonlSpanExporter(SpanExporter):
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def export(self, spans):
        with self.path.open("a", encoding="utf-8") as f:
            for sp in spans:
                f.write(sp.to_json(indent=None) + "\n")
        return SpanExportResult.SUCCESS

    def shutdown(self):
        pass


def setup(trace_file: str | Path, project_name: str = "quote-lock") -> tuple:
    """Returns (tracer, provider, mode). Safe to call more than once."""
    global _PROVIDER, _TRACER, _FILE_EXPORTER
    from fi_instrumentation import FITracer, register
    from fi_instrumentation.fi_types import ProjectType

    if _PROVIDER is None:
        cloud = bool(os.getenv("FI_API_KEY") and os.getenv("FI_SECRET_KEY"))
        if cloud:
            _PROVIDER = register(project_name=project_name, project_type=ProjectType.OBSERVE, verbose=False)
        else:
            # No Future AGI account: same traceAI provider, exported to a local file instead.
            _PROVIDER = register(project_name=project_name, project_type=ProjectType.OBSERVE,
                                 span_exporter=JsonlSpanExporter(os.devnull), batch=False, verbose=False)
        _PROVIDER.mode = "future-agi-cloud+local-file" if cloud else "local-file"
        if os.getenv("ANTHROPIC_API_KEY"):
            try:
                from traceai_anthropic import AnthropicInstrumentor
                AnthropicInstrumentor().instrument(tracer_provider=_PROVIDER)
            except Exception as e:  # instrumentation is optional; the run must not die for it
                print(f"[tracing] Anthropic instrumentation not active: {e}")
        _TRACER = FITracer(_PROVIDER.get_tracer("quote_lock"))
        _FILE_EXPORTER = JsonlSpanExporter(trace_file)
        _PROVIDER.add_span_processor(SimpleSpanProcessor(_FILE_EXPORTER))
    # one local file per run: point the single file exporter at this run's file
    _FILE_EXPORTER.path = Path(trace_file)
    _FILE_EXPORTER.path.parent.mkdir(parents=True, exist_ok=True)
    _FILE_EXPORTER.path.write_text("", encoding="utf-8")  # a fresh file per run
    return _TRACER, _PROVIDER, _PROVIDER.mode


def attrs(kind: str, input_value=None, output_value=None, **extra) -> dict:
    a = {"gen_ai.span.kind": kind}
    if input_value is not None:
        a["input.value"] = input_value if isinstance(input_value, str) else json.dumps(input_value, ensure_ascii=False)
    if output_value is not None:
        a["output.value"] = output_value if isinstance(output_value, str) else json.dumps(output_value, ensure_ascii=False)
    for k, v in extra.items():
        a[k] = v if isinstance(v, (str, int, float, bool)) else json.dumps(v, ensure_ascii=False)
    return a
