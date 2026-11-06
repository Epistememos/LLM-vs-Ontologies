# Pre-registration: cross-model re-run of Experiments 1-3 with open models

Written on 2026-11-06, before any TEST question was sent to any of the models below. The only model calls made
before this point were a pipeline smoke test on DEV (2 questions per condition) with `qwen2.5:3b`, a model that is not
part of this study; its results were deleted and are not used. Every later change is logged in [LOG.md](LOG.md).

## Question

Experiments 1-3 found no advantage for the ontology condition over code carrying the same knowledge, with one model
(Haiku 4.5), and Experiments 2 and 3 ended at a ceiling. This study asks whether those results hold with other models,
in particular weaker ones that may not reach the ceiling:

1. Does each experiment's pre-registered primary comparison come out the same way with open models?
2. Where Haiku hit the ceiling (Experiments 2 and 3), do weaker models separate the conditions?

## What stays fixed

Everything except the model is reused unchanged from the frozen experiments: questions, DEV/TEST splits, prompts
(versions frozen in each PREREG), artifacts (helpers, glue, ontologies, rules), harness logic, sandboxes, the 60 s code
and query timeout, the retry budget (one retry on errors only; A and A3 none), answer parsing and scoring. No prompt is
changed for any model: there are no prompt iterations in this study. `python tools/verify_frozen.py` must pass before
every run.

The frozen code is not edited. `run_crossmodel.py` replaces Experiment 1's `llm.call` at runtime with
`ollama_llm.call`, which sends the same system prompt and messages to a local Ollama server and returns the same
fields. Results are written to `crossmodel/results/`, never to the experiments' own `results/` folders.

## Models

Three open models from three developers, chosen to span sizes that run on the available hardware, before any TEST
result existed. All are the default 4-bit (Q4_K_M) Ollama builds, identified by their Ollama digests:

| Model | Developer | Parameters | Context limit | Ollama digest |
|---|---|---|---|---|
| `llama3.2:3b` | Meta | 3.2B | 131,072 | `a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72` |
| `qwen2.5:7b` | Alibaba | 7.6B | 32,768 | `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e` |
| `mistral:7b` | Mistral AI | 7.2B | 32,768 | `6577803aa9a036369e481d648a2baebb381ebc6e897f2bb9a766a2aa7bfbc1cf` |

None of the three has a separate reasoning ("thinking") mode, so all answer directly, as Haiku 4.5 did (no extended
thinking). Run order: `llama3.2:3b`, then `qwen2.5:7b`, then `mistral:7b`; within a model, Experiment 1, 2, then 3.

## Runtime settings

- Ollama 0.40.15 on one laptop (NVIDIA RTX 3050 Laptop GPU, 6 GB; 14 GB RAM), plugged in, sleep blocked during runs.
- Temperature 0, seed 0, at most 8,192 output tokens per call (the same limit as Experiments 1-3).
- Context window sized per call from the prompt length (estimated prompt × 1.15 + 8,192 output tokens, rounded up to
  1,024), capped at 32,768. The dry run shows every TEST prompt fits (largest window 28,672, Experiment 1 condition A
  on the 553-node graph). If a prompt would not fit, the call is flagged (`context_overflow`) and the affected
  questions are reported and excluded for that model, not hidden.
- Layers that do not fit in GPU memory run on the CPU (Ollama's default). This changes speed, not answers.
- Temperature 0 on a GPU is not guaranteed to be bit-for-bit repeatable; that is one reason for the repeats.

## Repeats and splits

- **TEST only** for results: Experiment 1, 91 questions × 4 conditions; Experiment 2, 51 × 3; Experiment 3, 53 × B3 and
  C3, and 35 × A3 (the two smaller graphs, as in Experiment 3). About 2,300 calls per model, 6,900 in total.
- **3 repeats per question**, each a fresh call (the repeat number is part of the cache key). F1 is averaged over the
  repeats per question before any comparison, as in Experiment 3. Experiments 1 and 2 originally had one run per
  question; this study uses three for all.
- DEV may be used only to check that the pipeline runs; it changes nothing.
- H2 (Experiment 3's change test) is not re-run: it measures edits to the artifacts, not the model.

## Analysis (per model, per experiment; `score_crossmodel.py`)

Each experiment's own scorer and its own pre-registered primary test, unchanged:

| Experiment | Primary comparison | Questions | Method |
|---|---|---|---|
| 1 | C − B+ | TEST levels L2-L4 | per-question paired bootstrap |
| 2 | C2 − B+ | TEST L4 | cluster bootstrap by question text (C2 − B++ secondary) |
| 3 | C3 − B3 | TEST cross-source | cluster bootstrap by question text × graph seed (A3 contrast descriptive) |

10,000 resamples, seed 0, 95% percentile intervals. A comparison is **supported** if the lower bound is above 0,
**contradicted** if the upper bound is below 0, otherwise **not supported**.

- **Multiplicity:** three models × three primary tests = nine tests. No correction is applied to the individual
  decisions, but a single supported or contradicted result is treated as tentative unless the same direction appears
  for at least two of the three models.
- **Reported for every model:** mean F1 per condition and graph size, parse rate, retries, timeouts, variation across
  repeats, runaway answers (calls stopped at the 8,192-token limit), context overflows, and median latency.
- **No pooling** across models, and no comparison against Haiku's numbers beyond showing them side by side.

## Failures and interruptions

- An answer that runs to the output limit, breaks the format, or crashes the sandbox is a failure of that condition and
  is scored as given (F1 0 when no answer is parsed), as in Experiments 1-3.
- If the machine or the server stops mid-run, the run resumes from the last saved answer; a call in flight is sent
  again. Saved answers are never re-run or replaced.

## Predictions (made before any TEST call)

- Every condition scores lower than with Haiku 4.5, and the 3B model lowest.
- **Experiment 1:** C − B+ negative for the smaller models, because writing correct SPARQL is harder for them than
  writing Python (the query-language confound seen with Haiku).
- **Experiments 2 and 3:** the ceilings break. The conditions with precomputed knowledge (B++, C2, B3, C3) stay well
  above prose or raw data (B+, A3). Between the two precomputed forms (C2 vs B++, C3 vs B3) I make no directional
  prediction; any gap is expected to come from query-language fluency rather than from the ontology.

## Budget

No API spend: the models run locally. Cost is laptop time, estimated at roughly 10-20 hours per 3B model and about
twice that per 7B model for the full TEST run.

## Frozen files (sha256, first 16 hex characters)

```
c905115ae3a43cf2 ollama_llm.py
41b44d895c9c8a08 run_crossmodel.py
1a431f66e631fed5 score_crossmodel.py
```
