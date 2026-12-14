"""One LLM call path for every pipeline: same model, same cache, same metering.

Responses are cached on disk keyed by (model, system, prompt, schema), so a rerun of `make eval` reproduces
every answer at zero cost and an interrupted run resumes where it stopped. FRESH=1 bypasses the cache to
re-measure latency live. A cached call reports the latency and tokens recorded when it was made, flagged
cached=True, so cost and latency figures are the ones actually paid, never zero.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path
from typing import Any, Type, TypeVar

from dotenv import load_dotenv
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

MODEL = os.environ.get("GEN_MODEL", "gemini-3.5-flash-lite")
IN_USD = float(os.environ.get("INPUT_USD_PER_MTOK", "0.30"))
OUT_USD = float(os.environ.get("OUTPUT_USD_PER_MTOK", "2.50"))
MIN_INTERVAL = float(os.environ.get("LLM_MIN_INTERVAL_SEC", "4.2"))  # free tier: stay under 15 requests/min
CACHE = ROOT / "cache" / "llm"
CACHE.mkdir(parents=True, exist_ok=True)

T = TypeVar("T", bound=BaseModel)
_lock = threading.Lock()
_last = [0.0]
_client = None


def _get_client():
    global _client
    if _client is None:
        from google import genai
        if not os.environ.get("GOOGLE_API_KEY"):
            raise RuntimeError(f"cache miss for {MODEL} and no GOOGLE_API_KEY: this prompt was never asked before")
        _client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])
    return _client


def _key(system: str, prompt: str, schema: str) -> str:
    h = hashlib.sha256(json.dumps([MODEL, system, prompt, schema]).encode()).hexdigest()
    return h


def _throttle() -> None:
    with _lock:
        wait = _last[0] + MIN_INTERVAL - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.monotonic()


class QuotaExhausted(RuntimeError):
    pass


def _ollama(prompt: str, system: str, schema: Type[T]) -> tuple[str, dict[str, Any]]:
    """Local model through Ollama's HTTP API: no key, no quota, $0. GEN_MODEL=ollama:<tag>."""
    import urllib.request
    body = {"model": MODEL.split(":", 1)[1], "stream": False, "think": False,
            "format": schema.model_json_schema(),
            "options": {"temperature": 0.0, "seed": 0, "num_ctx": int(os.environ.get("OLLAMA_NUM_CTX", "8192"))},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
    req = urllib.request.Request(os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434") + "/api/chat",
                                 data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=600) as resp:
        r = json.loads(resp.read())
    usage = {"in": r.get("prompt_eval_count", 0), "out": r.get("eval_count", 0), "usd": 0.0,
             "latency_s": round(time.perf_counter() - t0, 3), "model": MODEL}
    return r["message"]["content"] or "{}", usage


def generate(prompt: str, *, system: str, schema: Type[T]) -> tuple[T, dict[str, Any]]:
    """Return (parsed object, usage). usage = {in, out, usd, latency_s, cached, model}."""
    schema_json = json.dumps(schema.model_json_schema(), sort_keys=True)
    key = _key(system, prompt, schema_json)
    path = CACHE / key[:2] / f"{key}.json"
    if path.exists() and os.environ.get("FRESH") != "1":
        rec = json.loads(path.read_text())
        return schema.model_validate_json(rec["text"]), {**rec["usage"], "cached": True}

    if MODEL.startswith("ollama:"):
        text, usage = _ollama(prompt, system, schema)
        obj = schema.model_validate_json(text)
        if os.environ.get("CACHE_WRITE", "1") != "0":
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"text": text, "usage": usage}))
        return obj, {**usage, "cached": False}

    from google.genai import errors, types
    cfg = types.GenerateContentConfig(system_instruction=system, response_mime_type="application/json",
                                      response_schema=schema, temperature=0.0)
    delay = 10.0
    for attempt in range(8):
        _throttle()
        t0 = time.perf_counter()
        try:
            r = _get_client().models.generate_content(model=MODEL, contents=prompt, config=cfg)
        except errors.APIError as e:
            code = getattr(e, "code", None)
            msg = str(e)
            if code == 429 and ("PerDay" in msg or "per day" in msg.lower()):
                raise QuotaExhausted(msg[:300]) from e
            if code in (429, 500, 502, 503, 504) and attempt < 7:
                time.sleep(delay)
                delay = min(delay * 2, 120)
                continue
            raise
        latency = time.perf_counter() - t0
        um = r.usage_metadata
        tin = um.prompt_token_count or 0
        tout = (um.candidates_token_count or 0) + (getattr(um, "thoughts_token_count", 0) or 0)
        usage = {"in": tin, "out": tout, "usd": tin * IN_USD / 1e6 + tout * OUT_USD / 1e6,
                 "latency_s": round(latency, 3), "model": MODEL}
        text = r.text or "{}"
        obj = schema.model_validate_json(text)
        if os.environ.get("CACHE_WRITE", "1") != "0":  # repro runs re-ask without replacing the record
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"text": text, "usage": usage}))
        return obj, {**usage, "cached": False}
    raise RuntimeError("LLM retries exhausted")
