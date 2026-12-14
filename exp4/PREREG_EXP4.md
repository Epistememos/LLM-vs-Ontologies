# Pre-registration: Experiment 4, real data and imperfect resolution

Written on 2026-12-13, after the DEV pilot and before any TEST question was sent to any model under the conditions
below. The only model calls so far are the memorisation check (every question asked closed-book, no data) and the DEV
pilot; their results and every change they led to are in [LOG4.md](LOG4.md). The design and its history are in
[DESIGN.md](DESIGN.md). Every later change is logged in LOG4.md.

## Question

Experiments 1-3 and the cross-model re-run found no advantage for an ontology over code carrying the same knowledge,
on synthetic data where both setups resolved entities perfectly. Experiment 4 asks whether that holds on **real data**
(New York City public schools, 2018-19) where the entity resolution is **imperfect**, and whether either form handles
resolution errors or questions outside its built-in vocabulary better.

## Data, answer key and questions (frozen)

- **Sources:** School Locations 2018-19 (`9ck8-hj3u`), the Demographic Snapshot's 2018-19 rows (`c7ru-d68s`) and the
  Capacity and Utilization report of 2019-12-18 (`gkd7-3vk7`, 2018-19 enrolment), downloaded once by `fetch4.py`.
- **Answer key:** the city's own ID crosswalk (the 2019-20 School Locations list, `wg9x-4ke6`), held in `data/hidden/`
  and never shown to any condition. `key4.py` builds the exports the conditions see (city IDs removed) and the key.
- **Slices:** District 1 (D1, 34 schools), District 10 (D10, 101) and the Bronx (BX, 445).
- **Questions** (`questions4.py`, definitions in `truth4.py`), split once into DEV and TEST, never moved:

| Stratum | What it tests | TEST | DEV |
|---|---|---|---|
| clean | 5 cross-source kinds needing the sources linked by name (45) and 2 single-source controls (9) | 54 | 36 |
| exposed | cross-source questions involving a school the shared matching rules miss | 20 | 5 |
| h3 | questions needing logic neither setup computes (charter schools affected, largest displaced school, schools serving grade 12, schools whose primary building differs) | 24 | 12 |

## Conditions

All three get the same documentation (`docs4.py`: the exports, the authority rules, the definitions, the answer format,
and a `CAVEAT:` line any condition may add when it finds missing or unlinked data).

| Code | What the model gets | Runs on |
|---|---|---|
| **A4** | the three exports in the prompt; answers directly, no retry | D1 only (budget) |
| **B4** | writes one Python program over the exports with `glue4.py` (the shared matching rules plus every definition) | all slices |
| **C4** | writes one Python program over `graph.ttl` with rdflib: the rows as RDF records linked by the same matching rules, with every definition materialized by SPARQL rules (`to_rdf4.py`, `ontology4.ttl`, `rules4.py`) | all slices |

B4 and C4 share the matching rules (`match4.py`: no wrong links, 97-100% of links found, misses mostly charter schools
and District 75 programmes), the sandbox, the 60 s time limit and the retry budget (one retry, on errors only). They
differ only in how the knowledge is held and derived. `verify4.py` shows that they give the same answer to every
question (151 of 151) and that both equal the truth on every clean and H3 question, while on the exposed stratum
both are wrong on 10 of 25 (8 of 20 TEST). Prompt versions: A4 v1, B4 v2, C4 v2 (one clarity fix each, LOG4.md). No
prompt changes after this point.

## Models and settings

Haiku 4.5 (`claude-haiku-4-5-20251001`, through exp1's `llm.call`), GPT-4o-mini (`openai/gpt-4o-mini`) and Qwen 2.5
72B (`qwen/qwen-2.5-72b-instruct`), both through OpenRouter (`crossmodel/openrouter_llm.py`: temperature 0, seed 0,
hosts that support both). Temperature 0 throughout, the same 8,192-token output limit as before. **TEST: 2 repeats**
per question and condition (repeat 2 has its own cache key); scores are averaged over the repeats of a question
before any comparison.

## Hypotheses and analysis (`analyze4.py`)

Per model, on TEST, per-question paired bootstrap (exp1's algorithm: 10,000 resamples, seed 0, percentile intervals):

| | Comparison | Questions | Interval |
|---|---|---|---|
| **H1** (primary) | C4 − B4, mean F1 | clean cross-source (45) | 97.5% |
| **H2** (primary) | C4 − B4, silent-error rate: share of answers with F1 below 1 and no `CAVEAT:` line in the final reply or program output (lower is better, so a negative difference favours C4) | exposed (20) | 97.5% |
| H3 (exploratory) | C4 − B4, mean F1 | h3 (24) | 95% |

- **Decision:** supported if the lower bound is above 0, contradicted if the upper bound is below 0, otherwise not
  supported. The 97.5% intervals are a Bonferroni correction for the two primary tests.
- **Across models:** a single model's supported or contradicted result is tentative; a direction counts only if it
  holds for at least 2 of the 3 models. No pooling across models.
- **Reported for every model, descriptive:** mean F1, parse rate and caveat rate per condition and stratum; per kind
  and slice; the controls; error propagation on the exposed stratum (C4 − B4 mean F1); B4 − A4 and C4 − A4 on D1;
  H1 and H3 again without the questions the model answered correctly in the memorisation check (except the yes/no
  kind, where a closed-book success is a guess).

## Predictions (informed by DEV, which I have seen)

- **H1:** a tie at the ceiling for Haiku and Qwen (both scored 1.000 with both setups on clean DEV questions). For
  GPT-4o-mini, C4 below B4: on DEV its C4 programs wrote SPARQL that failed to parse or bound no result, while its B4
  programs were perfect. Overall I expect no consistent direction, or C4 below B4 for one model only.
- **H2:** a tie: on DEV both setups inherited the matching errors and almost never flagged them (1 caveat in 30
  exposed answers).
- **H3:** no directional prediction; DEV was mixed (C4 lower for Haiku and Qwen, higher for GPT-4o-mini, none
  significant on 12 questions).

## Failures and interruptions

As in Experiments 1-3: an answer that crashes, times out, breaks the format or runs to the output limit is a failure
of that condition and scored as given (F1 0 when no answer is parsed). If a run stops, it resumes from the last saved
answer; the request in flight is sent again; saved answers are never re-run or replaced.

## Budget

Dry run (`run4.py --dry-run`): TEST 1,566 calls, $4.02 expected, $6.43 with the 1.6x correction (Haiku $2.42,
Qwen $1.00, GPT-4o-mini $0.60). Spent before TEST (memorisation check and DEV): $1.19. Cap for Experiment 4: $9.

## Integrity

- `data/hidden/` is never read by any condition: an audit-hook guard in the harness process and in every sandbox
  program refuses it (tested by `test_run4.py`).
- I authored both the B4 and C4 artefacts with the same information; line counts and fixes are in LOG4.md.
- `python tools/verify_frozen.py` checks the files below before every commit and before the TEST run.

## Frozen files (sha256, first 16 hex characters)

```
66db9c35cb0e44c4 fetch4.py
6c68b57e1f123e55 key4.py
f4bbe13b41d17bab truth4.py
7b9f2ab3c2caccfc questions4.py
17e8b09fcf2c6262 match4.py
6d84eaec1b9e7a68 verify_match4.py
826bf4207828b0c6 glue4.py
b48224ab4d99efc2 to_rdf4.py
0a995cb47c8c384b ontology4.ttl
3c383db0603ec917 rules4.py
54027afc2bb0e9fc verify4.py
99d93e5e964eff7c docs4.py
7452afe3afcb3a1f run4.py
e71cf8e1595e632d score4.py
cb720b798ca0178e analyze4.py
f04918853183177a test_run4.py
cdf21f13d4676964 data/raw/MANIFEST.json
21a5f8fe89cf7f06 data/raw/locations.json
68e4b50a68cbcfe8 data/raw/demographics.json
9927cbd1acc8334f data/raw/capacity.json
0ad317ad425b5a16 data/hidden/crosswalk.json
c6614f56126e75ea data/hidden/key_D1.json
2b1607ad774dde34 data/hidden/key_D10.json
32d9e3287130e189 data/hidden/key_BX.json
8a3ecda24e42ce19 data/hidden/answers.json
a483f04a92d68185 data/questions.json
9b01841c3f547c41 data/exports/D1/locations.json
7d78131eef64243b data/exports/D1/demographics.json
afdc45f076be89d5 data/exports/D1/capacity.json
9e772409cbd85ae4 data/exports/D10/locations.json
f90e3823557a2f91 data/exports/D10/demographics.json
aa0d3d75f7da5c12 data/exports/D10/capacity.json
4313c38359ffaafe data/exports/BX/locations.json
3d3cd878a9005e09 data/exports/BX/demographics.json
468c5082b5b8ed12 data/exports/BX/capacity.json
77a25df4fc0c6d0a data/rdf/materialized_D1.ttl
5ba227b859a60ecd data/rdf/materialized_D10.ttl
77fa39f40e5f0f6e data/rdf/materialized_BX.ttl
```
