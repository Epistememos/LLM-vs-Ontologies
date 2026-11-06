# Cross-model study: log

Every change to the code, settings or plan after the pre-registration, with the evidence behind it.

## Before pre-registration (2026-11-06)

| Change | Reason / evidence |
|---|---|
| Built `ollama_llm.py` (a drop-in for exp1's `llm.call` that talks to local Ollama), `run_crossmodel.py` (runs the frozen harnesses with it, saving each answer as it arrives) and `score_crossmodel.py` (each experiment's own scorer and primary test). No frozen file changed. | `llm.py` is frozen in exp1's PREREG; every harness reaches the model only through `llm.call`, so swapping it at runtime leaves prompts, tools and parsing untouched. |
| First smoke test (`qwen2.5:3b`, DEV) ended in a Windows bugcheck 0x9F (driver power-state failure) as the GPU began its first answer, on battery power. No answer was saved. Added `keep_alive: 30m` so the model stays in GPU memory between calls. | Ollama's log shows the model fully on the GPU using about 2.4 of 6 GB, so not memory; fewer GPU power-state changes between calls. |
| Second smoke test (`qwen2.5:3b`, DEV, 2 questions per condition, plugged in): all 10 conditions ran end to end, no context overflow. One Experiment 2 question ran to the 8,192-token limit twice (first try and retry), taking 61 minutes; a later benchmark at the same window ran at 28 tokens/s (about 5 minutes for 8,192 tokens). | The slow call was most likely GPU throttling while on battery; the output limit is kept at 8,192, as in Experiments 1-3. |
| `score_crossmodel.py` reports "no eligible questions" instead of failing when a comparison has no questions. | The smoke test's two Experiment 1 questions were L1 lookups, which the primary test excludes. |
| Smoke-test results deleted; `qwen2.5:3b` is not a study model. Pre-registered the study in `PREREG_CROSSMODEL.md` and added it to `tools/verify_frozen.py`. | Keep only study runs in `results/`. |
