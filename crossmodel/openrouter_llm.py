"""openrouter_llm.py - drop-in replacement for exp1's llm.call that talks to hosted models through OpenRouter.

run_crossmodel.py swaps it in for llm.call at runtime (for model names with a "/", e.g. qwen/qwen-2.5-72b-instruct),
so the frozen harnesses run unchanged. Same signature and returned fields as llm.call. Every call is at temperature 0
with seed 0 and at most 8,192 output tokens, routed only to hosts that support those parameters
(provider.require_parameters). The host that answered and the cost OpenRouter charged are recorded per call.
Cached on disk under crossmodel/cache/<model>/<condition>-r<repeat>/<hash>.json, keyed like ollama_llm.

Needs OPENROUTER_API_KEY in the environment. Transient HTTP errors (429, 5xx, timeouts) are retried with a back-off;
they are infrastructure failures, not model retries, and never reach the harness's retry budget.
"""
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = None            # set by run_crossmodel.py
REPEAT = 1              # set by run_crossmodel.py
MAX_CTX = 32768         # not sent; kept so run_crossmodel can treat both clients alike
HTTP_TIMEOUT_S = 600
MAX_TOKENS = 8192       # identical to Experiments 1-3
TRANSIENT = {408, 429, 500, 502, 503, 504}


def approx_tokens(text):
    """Same offline estimate as exp1's llm.approx_tokens (~3.3 characters per token)."""
    return len(text) / 3.3


def _safe(name):
    return name.replace(":", "_").replace("/", "_")


def context_for(system, messages, max_tokens=MAX_TOKENS):
    """(window needed, estimated prompt tokens, overflow?) - hosted models take the prompt as is; the window is the
    model's own, checked by run_crossmodel against the published context length."""
    est = approx_tokens(system) + sum(approx_tokens(m["content"]) for m in messages)
    need = int(est * 1.15) + max_tokens
    return need, int(est), need > MAX_CTX


def _post(body):
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY is not set")
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {key}",
        "X-Title": "LLM-vs-Ontologies cross-model study"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_S) as r:
                resp = json.loads(r.read())
            if "error" in resp and resp["error"].get("code") in TRANSIENT and attempt < 5:
                raise urllib.error.HTTPError(URL, resp["error"]["code"], str(resp["error"]), None, None)
            return resp
        except urllib.error.HTTPError as e:
            if e.code not in TRANSIENT or attempt == 5:
                detail = e.read().decode(errors="replace")[:500] if e.fp else ""
                raise RuntimeError(f"OpenRouter HTTP {e.code}: {detail or e.reason}") from None
        except (urllib.error.URLError, TimeoutError):
            if attempt == 5:
                raise
        time.sleep(min(300, 10 * 2 ** attempt))


def call(condition, system, messages, cache_system=False, model=None, max_tokens=MAX_TOKENS):
    """One chat completion at temperature 0. Returns a dict with text, token counts, latency and cost in USD."""
    model = model or MODEL
    key = hashlib.sha256(json.dumps([condition, model, max_tokens, system, messages, REPEAT],
                                    sort_keys=True).encode()).hexdigest()[:24]
    path = CACHE / _safe(model) / f"{condition}-r{REPEAT}" / f"{key}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8")) | {"cached": True}

    body = {"model": model, "messages": [{"role": "system", "content": system}] + messages,
            "temperature": 0, "seed": 0, "max_tokens": max_tokens,
            "provider": {"require_parameters": True}, "usage": {"include": True}}
    t0 = time.time()
    resp = _post(body)
    latency = time.time() - t0
    if "error" in resp:
        raise RuntimeError(f"OpenRouter error: {resp['error']}")
    choice = resp["choices"][0]
    u = resp.get("usage", {})
    rec = dict(condition=condition, model=model, key=key, repeat=REPEAT, request_id=resp.get("id"),
               provider=resp.get("provider"), served_model=resp.get("model"),
               stop_reason=choice.get("finish_reason"), text=choice["message"].get("content") or "",
               tokens_in=u.get("prompt_tokens", 0), tokens_out=u.get("completion_tokens", 0),
               latency_s=round(latency, 3), cost_usd=float(u.get("cost") or 0.0),
               system=system, messages=messages)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, indent=1), encoding="utf-8")
    return rec | {"cached": False}


def model_info(model):
    """Published (input $/M, output $/M, context length) for a model, from OpenRouter's public model list."""
    with urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=30) as r:
        for m in json.loads(r.read())["data"]:
            if m["id"] == model:
                p = m["pricing"]
                return float(p["prompt"]) * 1e6, float(p["completion"]) * 1e6, m["context_length"]
    raise KeyError(f"{model} is not listed on OpenRouter")


def list_models():
    """Hosted models are not pulled; report the requested one as available if OpenRouter lists it."""
    return [MODEL] if MODEL and model_info(MODEL) else []
