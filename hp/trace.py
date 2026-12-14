"""Per-question trace: every graph call by name, every LLM call with tokens, cost and latency.

The agent reaches HydraDB only through `Trace.call`, so the trace is a complete record of what it read.
"""
from __future__ import annotations

import time
from typing import Any, Awaitable, Callable


class Trace:
    def __init__(self, qid: str):
        self.qid = qid
        self.t0 = time.perf_counter()
        self.steps: list[dict[str, Any]] = []
        self.llm: list[dict[str, Any]] = []

    async def call(self, name: str, fn: Callable[..., Awaitable[Any]], *args: Any, **kwargs: Any) -> Any:
        t = time.perf_counter()
        out = await fn(*args, **kwargs)
        rows = len(out) if hasattr(out, "__len__") else (len(getattr(out, "items", []) or []))
        self.steps.append({"call": name, "args": [str(a) for a in args] + [f"{k}={v}" for k, v in kwargs.items()],
                           "rows": rows, "ms": round((time.perf_counter() - t) * 1000, 1)})
        return out

    def note(self, name: str, **info: Any) -> None:
        self.steps.append({"call": name, **info})

    def add_llm(self, usage: dict[str, Any], kind: str) -> None:
        self.llm.append({"kind": kind, **usage})

    def summary(self) -> dict[str, Any]:
        graph_ms = sum(s.get("ms", 0) for s in self.steps if "ms" in s)
        return {
            "graph_calls": sum(1 for s in self.steps if "ms" in s),
            "graph_ms": round(graph_ms, 1),
            "llm_calls": len(self.llm),
            "tokens_in": sum(u["in"] for u in self.llm),
            "tokens_out": sum(u["out"] for u in self.llm),
            "usd": round(sum(u["usd"] for u in self.llm), 6),
            "llm_s": round(sum(u["latency_s"] for u in self.llm), 3),
            "wall_s": round(time.perf_counter() - self.t0, 3),
            "cached": all(u.get("cached") for u in self.llm) if self.llm else False,
        }
