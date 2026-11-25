"""ollama_llm.py - drop-in replacement for exp1's llm.call that talks to a local Ollama server.

run_crossmodel.py swaps it in for llm.call at runtime, so the frozen harnesses run unchanged with an open model.
Same signature and the same returned fields as llm.call. Every call is at temperature 0 with a fixed seed and is
cached on disk under crossmodel/cache/<model>/<condition>-r<repeat>/<hash>.json, keyed like llm.call plus the repeat
number (each repeat is a fresh call, as in Experiment 3).

Ollama silently drops the start of a prompt that does not fit its context window, so the window is sized per call
from the prompt length, capped at MAX_CTX, and any call whose estimated prompt would not fit is flagged
(context_overflow=True) rather than hidden.

Before each new (uncached) call, the GPU must be below COOL_DOWN_C; if not, the call waits until it is below
RESUME_C. This only paces the run on a laptop that overheats; it changes no prompt, setting or answer.
"""
import hashlib
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
MODEL = None            # set by run_crossmodel.py
REPEAT = 1              # set by run_crossmodel.py
MAX_CTX = 32768         # set by run_crossmodel.py (--max-ctx)
THINK = None            # None: the model's default; True / False: sent as Ollama's "think" option
HTTP_TIMEOUT_S = 3600   # local generation of a long answer can take minutes on a laptop GPU
MAX_TOKENS = 8192       # identical to Experiments 1-3
COOL_DOWN_C = 75        # wait before a new call when the GPU is at or above this temperature ...
RESUME_C = 65           # ... until it is below this one


def approx_tokens(text):
    """Same offline estimate as exp1's llm.approx_tokens (~3.3 characters per token)."""
    return len(text) / 3.3


def _safe(name):
    return name.replace(":", "_").replace("/", "_")


def gpu_temp():
    """GPU temperature in degrees C from nvidia-smi, or None if it cannot be read."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=15).stdout
        return int(out.split()[0])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def cool_down():
    """Block until the GPU is cool enough to start another call."""
    t = gpu_temp()
    if t is None or t < COOL_DOWN_C:
        return
    print(f"  GPU at {t} C: pausing until it is below {RESUME_C} C", flush=True)
    while t is not None and t >= RESUME_C:
        time.sleep(15)
        t = gpu_temp()


def context_for(system, messages, max_tokens=MAX_TOKENS):
    """(num_ctx to request, estimated prompt tokens, overflow?) for one call."""
    est = approx_tokens(system) + sum(approx_tokens(m["content"]) for m in messages)
    need = int(est * 1.15) + max_tokens
    return min(MAX_CTX, -(-need // 1024) * 1024), int(est), need > MAX_CTX


def call(condition, system, messages, cache_system=False, model=None, max_tokens=MAX_TOKENS):
    """One chat completion at temperature 0. Returns a dict with text, token counts, latency, cost (always 0)."""
    model = model or MODEL
    key = hashlib.sha256(json.dumps([condition, model, max_tokens, system, messages, REPEAT],
                                    sort_keys=True).encode()).hexdigest()[:24]
    path = CACHE / _safe(model) / f"{condition}-r{REPEAT}" / f"{key}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8")) | {"cached": True}

    cool_down()
    num_ctx, est, overflow = context_for(system, messages, max_tokens)
    # keep_alive holds the model in GPU memory between calls, so the laptop GPU is not powered down and up again
    # every few minutes (a power-state change was the suspected cause of a driver crash on the first smoke test).
    body = {"model": model, "stream": False, "keep_alive": "30m",
            "messages": [{"role": "system", "content": system}] + messages,
            "options": {"temperature": 0, "seed": 0, "num_ctx": num_ctx, "num_predict": max_tokens}}
    if THINK is not None:
        body["think"] = THINK
    req = urllib.request.Request(f"{HOST}/api/chat", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_S) as r:
            resp = json.loads(r.read())
    except urllib.error.HTTPError as e:
        # Ollama aborts a generation stuck repeating the same tokens and returns HTTP 500 with no text. That is a
        # runaway answer, so it is recorded as an empty reply (a failed answer), like one that hits the output limit.
        body = e.read().decode(errors="replace")
        if e.code != 500 or "repeat limit" not in body:
            raise
        resp = {"message": {"content": ""}, "done_reason": "repeat_limit"}
    latency = time.time() - t0
    msg = resp.get("message", {})
    rec = dict(condition=condition, model=model, key=key, repeat=REPEAT, stop_reason=resp.get("done_reason"),
               text=msg.get("content", ""), thinking=msg.get("thinking"),
               tokens_in=resp.get("prompt_eval_count", 0), tokens_out=resp.get("eval_count", 0),
               latency_s=round(latency, 3), cost_usd=0.0, num_ctx=num_ctx, est_prompt_tokens=est,
               context_overflow=overflow, system=system, messages=messages)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, indent=1), encoding="utf-8")
    return rec | {"cached": False}


def list_models():
    """Names of the models pulled into the local Ollama server."""
    with urllib.request.urlopen(f"{HOST}/api/tags", timeout=10) as r:
        return [m["name"] for m in json.loads(r.read())["models"]]
