# Blast Radius: consolidated report on four pre-registered experiments and a cross-model re-run

Experiments 1-4 and the cross-model re-run are complete. This report brings them together; each study's own
write-up, log and pre-registration remain the authority for its details: [Experiment 1](exp1/README.md),
[Experiment 2](exp2/README.md), [Experiment 3](exp3/README.md), [cross-model re-run](crossmodel/PREREG_CROSSMODEL.md),
[Experiment 4](exp4/README.md).

## Summary

| Study | Pre-registered primary test | Mean F1 difference [CI] | Decision |
|---|---|---|---|
| 1. Ontology vs documented code (Haiku 4.5) | C − B+ | **−0.005** [−0.055, +0.055] | not supported |
| 2. Executable definitions: ontology rules vs prose (Haiku 4.5) | C2 − B+ | **+0.026** [0.000, +0.071] | not supported |
| 3. Two conflicting sources: resolving ontology vs resolving Python (Haiku 4.5) | C3 − B3 | **0.000** [0.000, 0.000] | not supported (ceiling) |
| Cross-model re-run of 1-3 (5 models) | C3 − B3, per model | **−0.13 to +0.10** | no model reliably better; Mistral 24B worse (tentative) |
| 4. Real data, imperfect matching (3 models) | C4 − B4, per model (97.5% CI) | **0.000 / −0.243 / −0.089** | contradicted for 2 of 3 models: **ontology worse** |

Across four experiments and six models, an ontology never beat code that carried the same knowledge, and on real
data it did worse for two of three models. What made a large difference was doing the knowledge work before the model
sees anything: grounding with a tool and a schema (Experiment 1: C − A = +0.163), executable definitions (Experiment 2:
B+'s only error type disappeared in both encoded forms), and resolving conflicting sources (Experiment 3: +0.532 over
the model alone). Experiment 4 showed the other side of that work: when the resolution was wrong, every model passed
the error on as a confident answer, in either form. Python and RDF/OWL did the work equally well, and the Python
versions were smaller.

## 1. Thesis and why I tested it

> "LLMs grounded in an ontology are better at reasoning about system topology than LLMs alone."

Answering "what breaks if this datacenter fails?" means following dependency chains, replicas and ownership across a
company's whole infrastructure. Ontologies are widely promoted as the way to make language models reliable at this
kind of reasoning, and they are expensive to build. I wanted to know whether the ontology itself, as opposed to the
knowledge it carries or the tool used to query it, makes the difference.

Every study used the same discipline: exact ground truth computed independently of every harness (NetworkX on
synthetic graphs in Experiments 1-3, the city's own ID crosswalk in Experiment 4); a DEV/TEST split fixed once; prompts
frozen and the analysis pre-registered, with file hashes, before any TEST question was sent; temperature 0 and an
8192-token output limit; the same retry budget for every tool-using condition; and every change logged with its
evidence.

## 2. The pre-registered tests

### Experiment 1: does an ontology beat plain data and code?

**Design.** Four conditions answered 131 questions (DEV 40 / TEST 91) on graphs of 24, 117 and 553 nodes: A, the
LLM alone with the graph in its prompt; B, Python over raw JSON; B+, Python plus prose schema documentation; C, one
SPARQL query against an RDF graph described by an RDFS/OWL schema (`schema.ttl`), given the same prose documentation.
B+ separates "knowing the schema" from "having a formal ontology". Definitions such as "lost" and "down" were given as
prose in the question text to every condition.

**Primary result.** C − B+ on TEST levels L2-L4 (n = 61), paired bootstrap: **−0.005 [−0.055, +0.055]**.

**Decision.** Not supported. The interval is narrow and centred on zero: a tie. Grounding of either kind beat the LLM
alone (C − A = +0.163 [+0.083, +0.250]), and that gap grew with graph size. C's main weakness was region-failure logic
it had to write in SPARQL: 9 of its 12 non-survivor region-failure questions were valid queries with the wrong logic.

### Experiment 2: what if the ontology carries executable definitions?

**Design.** Definitions moved out of the questions and into each condition: B+ (prose docs), B++ (the same prose plus
`helpers.py`, 15 Python methods), and C2 (`ontology2.ttl` with rule-defined classes, materialized by 16 SPARQL CONSTRUCT
rules in 8 strata before querying). Both encodings reproduced the ground truth exactly before any model call. New
graphs of 23, 121 and 559 nodes; the failed region was asserted as data, never named in the question.

**Primary result.** C2 − B+ on 51 TEST L4 questions, cluster bootstrap over 45 question texts: **+0.026
[0.000, +0.071]**. Secondary, as predicted: C2 − B++ = **0.000 [0.000, 0.000]**.

**Decision.** Not supported. C2 and B++ both answered all 51 questions correctly; B+ scored 0.974, missing 2, both from
reading "primary" in the wrong direction. Two misses in 51 cannot exclude a zero difference.

### Experiment 3: two conflicting sources, changing definitions

**Design.** One hidden canonical graph per size (22, 120 and 567 nodes) exported twice, as a CMDB-style export and a
monitoring-style export with different identifiers, aliases, stale ghost records and contradictory facts, plus a fixed
rulebook saying which export is authoritative for what. A3: the LLM alone with both raw exports (22- and 120-node graphs
only, to save cost: on the largest graph every A3 question would carry both full exports). B3: Python glue (`glue.py`)
that resolves entities and implements the rules and definitions. C3: the same resolution and definitions as an RDF
conversion, 26 CONSTRUCT rules in 14 strata, and an ontology, queried with SPARQL. Both artifacts reproduced the hidden
resolution key and the ground truth before any model call. 53 TEST questions (44 cross-source, 9 single-source
controls), each asked 3 times.

**Primary result (H1).** C3 − B3 on the 44 cross-source questions, cluster bootstrap by question text × graph seed:
**0.000 [0.000, 0.000]**. Both conditions scored 1.000 on every cross-source question in every repeat.

**Decision.** Not supported, on ceiling grounds that were pre-registered: in the DEV pilot both conditions were above
the 0.90 ceiling in both rounds, and raising the noise could not move them, because both resolve the noise before the
model sees it.

**Descriptive contrast.** Against the LLM alone, on the two smaller graphs (30 cross-source questions): B3 − A3 =
C3 − A3 = **+0.532 [+0.377, +0.687]**. A3 scored 0.468 (0.287 on the 22-node graph, 0.649 on the 120-node graph);
half of its 60 wrong answers across repeats matched a planted integration trap.

**H2, change test (exploratory; two pre-specified changes, n = 1 each).** The CMDB field `datacenter` was renamed to
`site`, and the definition of "lost" changed for databases (29 of 53 TEST answers change).

| | Phase (a): unchanged artifacts, loud / silent / unaffected | Phase (b): code lines changed | Phase (b): mean F1 |
|---|---|---|---|
| B3 | 28 / 18 / 7 (F1 0.221) | 4 (`glue.py` +2/−2) | 0.981 |
| C3 | 53 / 0 / 0 (F1 0.000) | 4 (`to_rdf3.py` +1/−1, `rules3.py` +2/−0); 6 with an ontology comment | 1.000 |

C3's graph build failed before any model call, so all of its failures were loud. B3's glue failed with the same error,
but inside a sandbox: on retry, 25 programs worked around the rename and answered with the old definition, 18 of them
wrongly. The difference comes from where validation runs, not from the ontology. A changed definition raised no error
in either artifact. The edits run were smaller than the ones I first approved, with identical output on all three
graphs; the deviation is logged in `exp3/LOG3.md`.

### Cross-model re-run: do Experiments 1-3 hold with other models?

**Design.** The three frozen TEST sets, prompts, artifacts, harnesses and scorers, unchanged, with five other models:
Llama 3.2 3B run locally (4-bit, Ollama, on a 6 GB laptop GPU), and Llama 3.1 8B, Mistral Small 3.2 24B, Qwen 2.5 72B
and GPT-4o-mini through OpenRouter (temperature 0, seed 0). Three repeats per question, F1 averaged before any
comparison. Each experiment's own primary test. With 15 tests (5 models × 3), a single result is tentative unless the
same direction holds for at least 2 of the 5 models. An amendment replaced two local 7B models with the four hosted
ones before any of them had answered, because the laptop would have needed 7-9 more days.

**Primary results** (bold: the confidence interval excludes zero).

| Test | Llama 3B | Llama 8B | Mistral 24B | Qwen 72B | GPT-4o-mini | Across models |
|---|---|---|---|---|---|---|
| Exp 1: C − B+ | +0.08 | +0.08 | +0.04 | **+0.14** | **+0.25** | C above B+ (2 of 5) |
| Exp 2: C2 − B+ | 0.00 | **+0.43** | +0.02 | **+0.46** | **+0.41** | C2 above B+ (3 of 5) |
| Exp 3: C3 − B3 | +0.01 | +0.10 | **−0.13** | −0.05 | −0.02 | no direction (1 of 5, tentative) |

**Decision.** The ceilings broke and the main result held: no model did reliably better with the ontology than with
code carrying the same knowledge, and Mistral did reliably worse, mostly because about a third of its SPARQL answers
failed to parse. Against prose, structured knowledge helped the more capable models, and in Experiment 2 the Python
helpers gave about the same gain as the ontology rules (C2 − B++ was mixed: contradicted for Llama 3B and Mistral,
supported for Qwen). For the smallest models the tools were the obstacle: Llama 3B produced a usable answer only 18-39%
of the time when it had to write Python or SPARQL, and scored better reading the raw data alone. My prediction that
C − B+ would be negative for the smaller models in Experiment 1 was wrong.

### Experiment 4: real data, imperfect matching

**Design.** Three New York City Open Data datasets about the same public schools in 2018-19 (the locations list, a
demographic snapshot and a building capacity report), produced by different offices, so a school's name differs
between them: only 118 of 1,698 names match exactly between two of them. The city's own ID crosswalk is the hidden
answer key. The task is building blast radius ("If building M064 closes, how many students in grades 6 to 8 attend the
schools that have no other building?"), on District 1 (34 schools), District 10 (101) and the Bronx (445). Both setups
take their links from the same matching rules (school number, shared words, school type, equal enrolment), which made
no wrong link and found 97-100% of the right ones. B4 writes a Python program over the exports with glue; C4 writes a
Python program over an RDF graph built from the same links, with every definition materialized by SPARQL rules, queried
with rdflib. C was a program here, not one query as in Experiments 1-3, so that both setups could check for unlinked
records. Three models (Haiku 4.5, GPT-4o-mini, Qwen 2.5 72B), two repeats. 98 TEST questions in three strata: clean
(54), exposed (20, involving a school the matching rules miss) and h3 (24, logic neither setup computes). A direction
counts if at least 2 of the 3 models show it.

**Primary results.**

| Test | Haiku 4.5 | GPT-4o-mini | Qwen 2.5 72B | Across models |
|---|---|---|---|---|
| H1: C4 − B4, F1, 45 clean cross-source questions (97.5%) | 0.000 | **−0.243** [−0.363, −0.134] | **−0.089** [−0.178, −0.022] | C4 below B4 (2 of 3) |
| H2: C4 − B4, silent-error rate, 20 exposed questions (97.5%) | 0.000 | +0.200 [0.000, +0.425] | +0.050 [0.000, +0.125] | no direction |
| H3 (exploratory): C4 − B4, F1, 24 h3 questions (95%) | −0.083 | +0.117 | −0.133 | no direction |

**Decision.** H1 is contradicted for two of three models: with identical knowledge, the ontology form did worse.
GPT-4o-mini's C4 programs often failed to run or listed a school as its own neighbour; Qwen's often found nothing;
their B4 programs were nearly perfect; Haiku was perfect with both. H2 found no difference: on the exposed questions
40-60% of answers were wrong with either form, and none of the 240 B4 and C4 answers there carried a caveat, although
the unmatched records were one call away. H3 had no consistent direction. Dropping the questions a model answered
correctly closed-book changed nothing.

**Deviation.** A run stopped by hand restarted in the background, so 949 TEST answers were saved twice; the first saved
answer counts (pre-registered: saved answers are never replaced) and the others are archived in `exp4/results/`.

### Exploratory analyses across studies (not pre-registered)

Section 13 of the [notebook](notebook/blast_radius.ipynb) re-reads the committed results for every comparison of the
ontology with code carrying the same knowledge (Experiment 1's C − B+, Experiment 2's C2 − B++, Experiment 3's
C3 − B3, the same two in the cross-model re-run, Experiment 4's C4 − B4), with the experiments' own bootstraps.

- **Equivalence and power.** Using TOST at 5% (the 90% interval inside ±δ) and the minimum detectable effect at 80%
  power (2.8 × the bootstrap standard error), only Experiment 1 supports an equivalence claim: within ±0.048, with an
  MDE of 0.079. The perfect-score ties of Experiments 2 and 3 have zero variance and say nothing about equivalence;
  every other comparison has a margin between 0.10 and 0.36.
- **Meta-analysis.** A DerSimonian-Laird random-effects pool of the nine C3 − B3 and C4 − B4 runs gives
  **−0.042 [−0.082, −0.003]**, τ = 0.045, I² = 0.78; without the two Haiku ceiling runs, −0.065 [−0.138, +0.007]; over
  all sixteen comparisons, −0.028 [−0.056, 0.000]. The runs share questions within an experiment, so they are not
  independent, and the zero-variance runs' standard errors were floored at 0.01.
- **Error decomposition (Experiment 4).** With r the share of questions on which the tools' own answer is right and q
  the share of answers that reproduce it, observed accuracy is within a few points of r × q in every model, condition
  and stratum. On clean and h3 questions r = 1, so every error is a program error (GPT-4o-mini: q = 0.63 for C4 against
  0.99 for B4). On exposed questions r = 0.6; every wrong B4 answer repeated the tools' wrong answer, and C4 added
  program errors on top.

## 3. What each study ruled out

| Possible explanation for "ontologies help" | Tested by | Outcome |
|---|---|---|
| **Tools vs ontology.** The ontology condition wins only because it has a query tool and the others do not. | Exp 1: B+ got a tool and the same schema documentation as C | C tied B+. Grounding beat the LLM alone, but the formal ontology added nothing over documented code. |
| **Thin ontology.** Experiment 1's ontology was a typed graph with no derived concepts, so it was never asked to do ontology work. | Exp 2: rule-defined classes materialized before querying | C2 tied equivalent Python helpers exactly (0.000). |
| **Prose vs executable definitions.** The ontology's value is encoding definitions so they can be executed, not merely described. | Exp 2: B+ (prose) vs B++ (Python) vs C2 (rules) | Executable definitions in either form removed B+'s only error type, but the effect (2 of 51 questions) did not pass the test, and the form made no difference. |
| **Single source.** Ontologies pay off when several sources disagree and must be reconciled. | Exp 3, H1: two conflicting exports | Resolving the sources mattered a great deal (+0.532 over the LLM alone); doing it in an ontology rather than Python did not (0.000). |
| **Static definitions.** Ontologies pay off when the data and definitions change. | Exp 3, H2: a field rename and a definition change | Same edit size (4 code lines each). The ontology broke loudly and the code silently, because of where validation ran, which code can also do. Exploratory, n = 1 per change. |
| **One model at the ceiling.** The ties only reflect one strong model that solves everything. | Cross-model re-run: five models from 3B to GPT-4o-mini | With the ceilings broken, no model did reliably better with the ontology than with equivalent code. |
| **Synthetic data, perfect resolution.** Ontologies pay off on real data, where matching is imperfect. | Exp 4: real NYC data, a shared imperfect matcher | The ontology did worse for two of three models, and matching errors propagated silently in both forms. |

## 4. What the results do not show

- **Few models, none at the frontier.** Haiku 4.5 in Experiments 1-3, five more models in the re-run, three in
  Experiment 4 (up to Qwen 2.5 72B and GPT-4o-mini). A much stronger model could behave differently.
- **Mostly synthetic data.** Experiments 1-3 come from one generator, with noise planted by a program. Experiment 4 is
  real, but one city, one domain and one school year, chosen because an official crosswalk made an exact answer key
  possible.
- **One matcher.** In Experiment 4 both setups share the matching rules I wrote, so H1 compares forms, not matchers; a
  different matcher would change the exposed stratum.
- **Ceilings in Experiments 2 and 3.** C2 and B++ were perfect, B+ nearly so (0.974); B3 and C3 were perfect. These ties
  are ties at the top; the cross-model re-run and Experiment 4 are where the forms could separate.
- **Strata added after a DEV pilot.** Experiment 4's exposed and h3 strata were added after DEV, by rule and before any
  model saw them, and pre-registered; but they exist because of DEV.
- **H2 of Experiment 3 is n = 1 per change.** Two changes, one run each: case studies, not estimates.
- **Ontology construction cost is only partly measured.** Code lines throughout; build time only in Experiment 4
  (about 1 h 30 for each setup). Nothing here captures the cost of modelling a real business.
- **Small numbers.** 61, 51, 44 and 45 questions in the main primary tests; every per-size, per-kind or per-trap
  breakdown is exploratory.

## 5. Authoring effort and cost

**Authoring effort** (code lines: non-blank, excluding comments and docstrings; fixes needed after writing, before
matching the ground truth)

| Experiment | Code / helpers | Lines | Fixes | Ontology / rules | Lines | Fixes |
|---|---|---|---|---|---|---|
| 2 | `helpers.py` (B++) | 88 | 0 | `rules.py` + `ontology2.ttl` (C2) | 72 + 50 = 122 | 1 |
| 3 | `glue.py` (B3) | 83 | 0 | `to_rdf3.py` + `rules3.py` + `ontology3.ttl` (C3) | 52 + 102 + 47 = 201 | 0 |
| 3, H2 edits | `glue.py` | 4 changed | 0 | `to_rdf3.py`, `rules3.py` (+ ontology comment) | 4 changed (6) | 0 |
| 4 | `glue4.py` (B4) | 75 | 1 | `to_rdf4.py` + `ontology4.ttl` + `rules4.py` (C4) | 53 + 36 + 90 = 179 | 1 |

Experiment 1 had no executable artifacts to compare: its ontology was a schema, and the code conditions wrote their
programs per question. In Experiments 2, 3 and 4 the ontology version needed 1.4, 2.4 and 2.4 times the code of the
Python version for identical behaviour. In Experiment 4, where build time was recorded, each took about 1 h 30; both
also used the same 112-line matcher.

**API cost**

| | Spent |
|---|---|
| Experiment 1 (Haiku 4.5) | $3.08 |
| Experiment 2 (Haiku 4.5) | $0.84 |
| Experiment 3 (Haiku 4.5; DEV pilot $0.68, TEST $2.22, H2 $1.17) | $4.07 |
| Cross-model re-run (OpenRouter; the local model is free) | $4.23 |
| Experiment 4 (all three models; memorisation check and DEV $1.19, TEST $5.39 of which $2.11 duplicates) | $6.58 |
| **Total** | **$18.80** |

Experiments 1-3 total $7.99 from per-phase figures (the model-call cache totals $7.98, the difference being rounding).

## 6. Next steps

- **An ontology without a query language.** In Experiment 4 the ontology arm was a Python program, but the models still
  wrote SPARQL inside it, and that is where they failed. An arm that reads the same graph through typed Python objects
  would separate the knowledge form from query-language fluency.
- **Error detection built into the layer.** No model used the list of unmatched records. A next test would give both
  forms a layer that refuses or flags answers touching an unmatched record, in code and as ontology constraints (for
  example SHACL), and measure the silent-error rate again.
- **Matching without an answer key.** Domains with no official crosswalk, scored on a hand-labelled sample.
- **A larger maintenance test**, with more changes than Experiment 3's two, made by someone other than the person who
  built the artifacts.

## Sources

| Study | Write-up | Pre-registration | Log | Effort |
|---|---|---|---|---|
| 1 | [exp1/README.md](exp1/README.md), [exp1/ADDENDUM.md](exp1/ADDENDUM.md) | [exp1/PREREG.md](exp1/PREREG.md) | [exp1/PROMPT_LOG.md](exp1/PROMPT_LOG.md) | n/a |
| 2 | [exp2/README.md](exp2/README.md) | [exp2/PREREG_EXP2.md](exp2/PREREG_EXP2.md) | [exp2/LOG.md](exp2/LOG.md) | [exp2/EFFORT.md](exp2/EFFORT.md) |
| 3 | [exp3/README.md](exp3/README.md) | [exp3/PREREG_EXP3.md](exp3/PREREG_EXP3.md) | [exp3/LOG3.md](exp3/LOG3.md) | [exp3/EFFORT3.md](exp3/EFFORT3.md) |
| Cross-model | [README.md](README.md#cross-model-re-run-does-it-hold-with-other-models) | [crossmodel/PREREG_CROSSMODEL.md](crossmodel/PREREG_CROSSMODEL.md) | [crossmodel/LOG.md](crossmodel/LOG.md) | n/a |
| 4 | [exp4/README.md](exp4/README.md) | [exp4/PREREG_EXP4.md](exp4/PREREG_EXP4.md) | [exp4/LOG4.md](exp4/LOG4.md) | in the write-up and log |

Frozen files are checked with `python tools/verify_frozen.py`; [PROGRESS.md](PROGRESS.md) lists every commit and the
decisions behind it.
