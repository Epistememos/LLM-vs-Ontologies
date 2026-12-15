# Blast Radius: do ontologies help AI reason about how systems depend on each other?

## TL;DR

Four pre-registered experiments tested whether an AI model answers questions about how systems depend on each other
better when it works from an ontology than from the same knowledge in other forms. In no head-to-head test did the
ontology beat ordinary code carrying the same knowledge, and on real data it did worse for two of three models. What
made the difference was the work done before the AI saw anything:

1. **Resolving entities across sources.** With two conflicting sources, the AI alone scored 0.47; once the sources were
   resolved for it, by Python or by an ontology, it scored 1.00 (Experiment 3).
2. **Precomputing definitions.** Turning definitions like "down" and "lost" into ready-made lookups removed the
   remaining errors: 0.97 → 1.00, using about a fifth of the text and a quarter of the time (Experiment 2).
3. **Where failures get caught.** When a data field was renamed, the ontology failed loudly, while the AI patched
   around the same failure in the Python setup and gave 18 of 53 answers that looked normal but were wrong
   (Experiment 3, exploratory).

A pre-registered re-run with five other models, from a 3B model on my laptop to GPT-4o-mini, broke the ceilings and
gave the same answer: against code carrying the same knowledge, the ontology was never reliably better. Against prose,
it was clearly better for the more capable models.

Experiment 4 moved to real data (New York City public schools) with imperfect matching between sources. The ontology
again gave no advantage, two of three models made more mistakes writing queries against it than calling equivalent
Python, and every model passed matching errors on as confident, unflagged answers, whichever form it used.

### Why I did this project

Ontologies are sold as the way to make AI reliable on business data, and they cost a lot to build. But the evidence
usually compares an AI given an ontology with an AI given much less, so it cannot say whether the gain comes from the
ontology or simply from the knowledge put into it. I wanted a fair test: give both sides exactly the same knowledge,
change only its form, and decide in advance what result would count. The answer matters to anyone choosing between
investing in ontology tooling and investing in the data work underneath it.

Read more: [research notebook](notebook/blast_radius.ipynb) ·
[Experiment 1](exp1/README.md) · [Experiment 2](exp2/README.md) · [Experiment 3](exp3/README.md) ·
[Experiment 4](exp4/README.md) · [consolidated report](REPORT.md)

![Every pre-registered comparison with its confidence interval, for Experiments 1-3, the cross-model re-run and Experiment 4](notebook/summary_ci.png)

*Every study's comparisons, recomputed from the committed results by `tools/summary_figure.py` and checked against the
published values: Experiments 1-3 (Haiku 4.5), the cross-model re-run's ontology-vs-equivalent-code test for each of
its five models, and Experiment 4's H1 for each of its three models (97.5% intervals, as pre-registered). Bold rows
are the pre-registered primary tests.*

### All results at a glance

| | Question | Pre-registered result | Caveat | Status |
|---|---|---|---|---|
| **[Experiment 1](exp1/README.md)** | Does an ontology (RDF + RDFS/OWL schema, queried with SPARQL) beat an LLM alone, and beat Python code given the same schema documentation? | C − B+ = **−0.005** [−0.055, +0.055]: **not supported**. Ontology and documented code tie; both beat the LLM alone (C − A = +0.163 [+0.083, +0.250]) | The ontology arm's failures may partly reflect lower model fluency in SPARQL than in Python (see below) | complete, tag `exp1-final` |
| **[Experiment 2](exp2/README.md)** | Do *executable* definitions encoded in an ontology (rule-defined classes, materialized before querying) beat the same definitions written as prose? | C2 − B+ = **+0.026** [0.000, +0.071]: **not supported**. Ontology rules and equivalent Python helpers tie exactly (C2 − B++ = 0.000, as predicted) | Ceiling: prose scored 0.97 and both encoded forms 1.00, so little room was left to show a difference | complete, tag `exp2-final` |
| **[Experiment 3](exp3/README.md)** | Do ontologies pay off with two sources that name the same entities differently (H1), and when definitions change over time (H2)? | C3 − B3 = **0.000** [0.000, 0.000]: **not supported**, both perfect, as expected on ceiling grounds. Both beat the LLM alone (B3 − A3 = C3 − A3 = +0.532 [+0.377, +0.687], two smaller graphs). H2 (exploratory): unchanged C3 broke loudly on all 53 questions, unchanged B3 silently on 18; after 4 changed code lines each, B3 0.981, C3 1.000 | Ceiling: both resolving setups were perfect, so the test could not have shown a difference either way. H2 is two changes, tried once each | complete |
| **[Cross-model re-run](#cross-model-re-run-does-it-hold-with-other-models)** | Do the three primary tests come out the same way with five other models, from 3B to GPT-4o-mini? | Ontology vs equivalent code (C3 − B3): **no reliable advantage for any model** (Mistral 24B −0.125, contradicted; the rest include 0). Ontology vs prose: **better for 2 of 5 models** in Experiment 1 and **3 of 5** in Experiment 2 | Results count only when the same direction appears for at least 2 of the 5 models. The two smallest models often failed to produce a usable answer when they had to write code or queries | complete, TEST, 3 repeats |
| **[Experiment 4](exp4/README.md)** | On real data (NYC public schools) with imperfect matching, does an ontology beat code holding the same knowledge (H1), and does either handle matching errors better (H2)? Three models | H1 C4 − B4: Haiku **0.000**, GPT-4o-mini **−0.243** [−0.363, −0.134], Qwen **−0.089** [−0.178, −0.022]: **ontology worse** (2 of 3). H2 silent errors: **no difference**; no model flagged a single matching error | Both setups share one matcher (no wrong links, 97-100% found), so H1 compares forms. The h3 and exposed question sets were added after the DEV pilot, before pre-registration | complete, TEST, 2 repeats |

All differences are mean paired F1 differences on the pre-registered exam questions, with 95% bootstrap confidence
intervals. The condition codes (A, B, B+, C, ...) are explained in the [legend](#condition-codes).

---

## Why this question

When a datacenter goes down at a large company, someone has to answer a hard question fast: *what else breaks?*
Which services stop working, which customers are affected, which contracts are breached? This is called the
**blast radius** of a failure, and answering it means following chains of dependencies across hundreds of systems.

Companies increasingly want AI assistants, built on large language models (the kind of AI behind assistants like
ChatGPT or Claude), to answer questions like this. A popular claim is that these assistants work much better if they
are given an **ontology**: a formal, machine-readable description of what exists in the business and how it all
connects. A widely cited benchmark from data.world reported that GPT-4 answered enterprise questions correctly 54% of
the time over a knowledge graph against 16% over the raw SQL database
([Sequeda, Allemang and Jacob, 2023](https://arxiv.org/abs/2311.07509)); a follow-up by two of the same authors is
titled "Ontologies to the Rescue!" ([Allemang and Sequeda, 2024](https://arxiv.org/abs/2405.11706)); and Palantir
presents its Ontology as the layer through which its AI platform works with an organisation's data, logic and actions
([Palantir Foundry documentation](https://www.palantir.com/docs/foundry/platform-overview/overview/)). Ontologies
are expensive to build, so it matters whether the claim is true.

This repository is a series of small, carefully controlled experiments that test it:

> "AI models grounded in an ontology are better at reasoning about how systems depend on each other than AI models alone."

Short answer: **when the ontology and Python code carried the same resolved facts and the same definitions, they
performed identically.** In Experiments 2 and 3 both reached near-ceiling scores, so those tests could not have shown a
difference either way. What clearly helped was the work an ontology is supposed to do, resolving what things are and
computing what they mean before the AI is asked, whichever technology does it. The rest of this page explains how I
tested that, what I found, and what I think it means.

---

## Contents

1. [Key ideas in plain words](#key-ideas-in-plain-words)
2. [How the experiments work](#how-the-experiments-work)
3. [What I found, experiment by experiment](#what-i-found-experiment-by-experiment)
4. [What this means for ontologies](#what-this-means-for-ontologies)
5. [What these experiments cannot tell you](#what-these-experiments-cannot-tell-you)
6. [Related work](#related-work)
7. [Future work](#future-work)
8. [Glossary](#glossary)
9. [For technical readers](#for-technical-readers)

---

## Key ideas in plain words

**Large language model (LLM).** The kind of AI behind chat assistants. It reads text and writes text. It is very
good with language, but it can make mistakes when it has to keep track of many precise facts at once, such as a long
list of which system depends on which. Experiments 1-3 use one model, Anthropic's Haiku 4.5
(`claude-haiku-4-5-20251001`), run at temperature 0, which makes answers nearly deterministic; every response is also
cached. A later re-run repeats all three with five other models.

**Infrastructure as a map.** A company's technology looks like a map of connected points: *services* (the software
that does the work, like a checkout service), *databases* (where data is stored), *teams* that own them, *regions*
(the datacenters where they run), and *SLAs* (contracts promising a level of availability to customers). Arrows show
what depends on what. If the checkout service needs the payments database, and the payments database runs only in a
datacenter in Frankfurt, then a Frankfurt outage takes checkout down too, even if checkout itself runs elsewhere.
Many services also have **replicas**, backup copies in another region, which can keep them alive when one region fails.

**Ontology.** Think of it as a combination of a dictionary and a rulebook for a business, written so that a computer
can use it. It says what kinds of things exist ("a customer-facing service is a kind of service"), how they relate
("a service depends on a database"), and sometimes rules for working things out ("a service is down if anything it
depends on is down"). Ontologies are usually written in special standard languages (RDF and OWL) and questioned
with a matching query language (SPARQL).

**Grounding.** Giving an AI real, structured information to work from instead of asking it to rely on memory or on a
wall of pasted text.

**The question being tested.** If I give the AI the same knowledge in different forms (raw data, data plus a manual,
data plus ready-made code, or a formal ontology), does the ontology form produce better answers?

---

## How the experiments work

### A made-up company with known answers

Each experiment builds a fictional company's infrastructure from scratch, at three sizes: about 24, 120 and 550
connected items. Because I generate it myself, I know the correct answer to every question exactly, computed by a
separate program that never shares code with the AI setups being tested. I also plant tricky cases on purpose: a
database that fails deep inside a chain of dependencies, a service that survives only because of its backup copy, rule
violations hidden in the data.

### The questions

The AI is asked questions like:

- "Which team owns the payments service?" (simple lookup)
- "Which services depend, directly or indirectly, on database X?" (following chains)
- "If the Frankfurt datacenter fails, which customer contracts (SLAs) are breached?" (failure analysis)
- "Which services break the rule that critical services must not depend on low-priority ones?" (rule checking)

Each answer is a list of names, a yes/no, or a number, so it can be graded automatically.

### The setups being compared

Each experiment gives the same AI the same questions about the same company, but with different help. Roughly:

| Setup | What the AI gets | Everyday comparison |
|---|---|---|
| **AI alone** (A, A3) | the whole map pasted into its instructions | memorizing a city map and answering from memory |
| **AI + code** (B) | the data files and the ability to write and run a small program | being handed the map and a calculator |
| **AI + code + manual** (B+) | the same, plus a written description of what everything means | the map, a calculator and a guidebook |
| **AI + ready-made tools** (B++, B3) | the same, plus pre-written functions that already compute things like "what is down" | a navigation app that already knows the routes |
| **AI + ontology** (C, C2, C3) | a formal ontology describing everything, which it questions with SPARQL | a professionally built atlas with an index and rules |

#### Condition codes

| Code | Experiment | Description |
|---|---|---|
| **A** | 1 | AI alone: the whole graph in the prompt |
| **B** | 1 | AI + code: Python over the raw data |
| **B+** | 1, 2 | AI + code + manual: Python plus a prose description (in Experiment 2, the prose carries the definitions) |
| **C** | 1 | AI + ontology: one SPARQL query against an RDF graph with an RDFS/OWL schema |
| **B++** | 2 | AI + ready-made tools: B+ plus Python helper functions implementing every definition |
| **C2** | 2 | AI + ontology with rules: definitions computed in advance by SPARQL rules, then one SPARQL query |
| **A3** | 3 | AI alone, reading both raw, conflicting sources |
| **B3** | 3 | AI + ready-made tools: Python glue that resolves both sources and implements every definition |
| **C3** | 3 | AI + ontology: both sources resolved into one RDF graph with rules, then one SPARQL query |
| **A4** | 4 | AI alone, reading the three raw school exports (District 1 only) |
| **B4** | 4 | AI + glue: a Python program over the exports with a library that matches the sources and implements every definition |
| **C4** | 4 | AI + ontology: a Python program over an RDF graph built from the same matches, with every definition materialized by rules (queried with rdflib/SPARQL) |

### How answers are scored

Each answer gets a score from **0 to 1** (called **F1**). For a list answer, it balances two things: did the AI
include every correct item, and did it avoid adding wrong ones? A perfect answer scores 1. An answer that finds half
the right items and nothing wrong scores about 0.67. A yes/no or number is either right (1) or wrong (0). The scores
reported are averages over many questions.

### How I kept it fair

Testing AI is easy to fool yourself with: you can keep adjusting things until your favourite setup wins. To avoid
that, every experiment follows the same discipline, borrowed from clinical research:

- **Practice questions and exam questions.** Questions are split in advance into a practice set (DEV), which I may use
  to fix genuine bugs, and an exam set (TEST), which no setup sees until the very end and which is run once.
- **Rules written down before the exam.** Before any exam question is run, I write down and lock (*pre-register*) the
  exact comparison, how it will be calculated, and what result would count as supporting or contradicting the claim.
  Every locked file is fingerprinted, so any later change would be detectable.
- **Same budget for everyone.** Every setup gets the same AI model, the same instructions about answer format, and
  the same number of retries if its program crashes.
- **Honest uncertainty.** Each comparison comes with a **95% confidence interval**, a range of plausible values for
  the true difference. If the range includes zero, the experiment cannot tell the setups apart.
- **Report everything.** Results are published whether or not they support the claim. Every change made along the
  way is logged with its reason.

---

## What I found, experiment by experiment

The pre-registered numbers are in the [table above](#all-results-at-a-glance); this section explains them.

### Experiment 1: does an ontology beat plain data and code?

**Setup.** Four setups: AI alone (A), AI + code (B), AI + code + manual (B+), and AI + ontology (C). The key
comparison was the ontology (C) against code + manual (B+), because both had the same knowledge; only the form
differed.

**Results** (exam set, average score on the reasoning questions):

| AI alone (A) | AI + code (B) | AI + code + manual (B+) | AI + ontology (C) |
|---|---|---|---|
| 0.77 | 0.88 | 0.94 | 0.94 |

- **Organized data plus a tool beat memory, by a lot, and more so as the company grew.** On the largest company,
  the AI alone (A) scored 0.54 while the ontology setup (C) scored 0.89.
- **The ontology (C) tied with code plus a manual (B+)**: essentially zero difference, so by the rules I wrote in
  advance the claim was **not supported**.
- **Where the ontology setup struggled:** failure questions. To answer "is this database lost if Frankfurt fails?",
  the AI had to write a query meaning "*every* backup copy of it is in Frankfurt". It wrote that logic wrong in 9 of
  12 such questions, most often checking one copy instead of all of them. On questions that needed path lengths or
  path counts, it scored 0.44 while the code setups scored 0.89-1.00.
- **Caveat:** these SPARQL failures may reflect the model being less fluent in SPARQL than in Python, and SPARQL
  property paths cannot count hops. That is a query-language and training-data confound, not necessarily a property
  of ontologies.

**My diagnosis afterwards.** The ontology in Experiment 1 was thin. It described what kinds of things existed, but
the hard ideas, like "lost" and "down", were only explained in words inside each question. So the experiment really
compared "a query language plus a description" against "code plus the same description". It never gave the ontology
the job that ontologies are meant to do. That shaped Experiment 2. Details: [Experiment 1 write-up](exp1/README.md),
[addendum](exp1/ADDENDUM.md).

### Experiment 2: what if the ontology does the reasoning in advance?

**Setup.** This time the ontology came with **rules** that work out "lost", "down", "breached" and "primary" for
every item in advance, so the AI only had to look the answers up (C2). It was compared with two setups holding the
exact same definitions: written as a manual (B+), and written as ready-made Python functions (B++).

**Results** (exam set, failure and rule-checking questions):

| Definitions as a manual (B+) | Definitions as Python functions (B++) | Definitions as ontology rules (C2) |
|---|---|---|
| 0.97 | 1.00 | 1.00 |

- **Doing the reasoning in advance removed the remaining mistakes.** The manual-only setup (B+) got 2 of 51 questions
  wrong, both from misreading what "primary" means. Both pre-computed setups got everything right, and they answered
  with about a fifth of the text and in about a quarter of the time.
- **But the ontology (C2) was no better than the equivalent Python (B++).** Both scored a perfect 1.00. The ontology's
  advantage over the manual was too small to rule out zero, so the claim was again **not supported**.
- **Caveat: the test hit a ceiling.** I predicted this beforehand: when even the weakest setup scores 0.97 and the
  other two score 1.00, there is little room left to show a difference, so this tie says nothing about harder
  questions. Details: [Experiment 2 write-up](exp2/README.md).

### Experiment 3: the situation ontologies are made for

**Setup.** Real companies rarely have one clean list of their systems. They have several systems that each keep
their own records and disagree. Experiment 3 recreates that with two sources describing the same infrastructure:

- an **asset inventory** (a CMDB) that calls a service `CI-04821` with the name `payments_search_svc`;
- a **monitoring system** that calls the same service `mon:payments-search`, "Payments Search Service" or
  `pay-sea-svc-v2`.

The two sources also contain deliberate problems: some records describe systems that were shut down long ago, and
some facts contradict each other (one source says a service runs in Frankfurt, the other says Singapore). A fixed
rulebook says which source to trust for which kind of fact. Three setups answered the questions: the AI alone reading
both raw sources (A3), the AI with Python glue code that resolves the conflicts (B3), and the AI with an ontology
that resolves the same conflicts (C3). Each exam question was asked three times.

Two hypotheses were tested separately:

- **H1 (accuracy):** with two disagreeing sources, does an ontology that resolves the conflicts beat Python code that
  resolves the same conflicts?
- **H2 (maintenance):** when the business changes (a field is renamed in one source, and the definition of "lost" is
  changed), does the ontology need fewer edits and cause fewer silent errors than the code?

**Results** (exam set, questions that need both sources):

| AI alone, reading both raw sources (A3) | AI + Python glue that resolves the conflicts (B3) | AI + ontology that resolves the conflicts (C3) |
|---|---|---|
| 0.47 (two smaller companies only) | 1.00 | 1.00 |

The AI alone (A3) was run on the two smaller companies only, as pre-registered, to save cost: on the largest company
every A3 question carries both full raw exports in the prompt, and A3 was a descriptive comparison, not part of the
primary test.

- **The ontology (C3) tied with the Python glue (B3): both were perfect**, so by the rules I wrote in advance H1 was
  **not supported**. **Caveat: this is a ceiling**, and I expected it before the exam: in the practice round both
  setups were already near perfect, and making the sources messier could not change that, because the resolving
  happens before the AI is involved. The test could not have shown a difference either way.
- **Resolving the sources first is what made the difference.** On the two smaller companies, either form of resolved
  knowledge beat the AI alone by +0.53 (confidence range +0.38 to +0.69). Half of the AI's own mistakes matched a
  specific integration error, such as ignoring the monitoring system or trusting the wrong source.
- **The ontology took more code to build:** 201 lines of conversion, rules and schema against 83 lines of Python, for
  the same behaviour.

**What happened when things changed (H2, exploratory: two changes, tried once each).**

- **Before any fix, the two setups broke differently.** The ontology (C3) could not even be built from the renamed
  data, so it failed loudly on every question. The Python setup (B3) also crashed at first, but on its retry the AI
  often patched the data itself and carried on, using the old definition of "lost": 18 of the 53 answers came back
  looking normal but wrong. Of the other 35, 28 still crashed and gave no answer, and 7 were correct. A silent wrong
  answer is worse than a crash, because nobody knows to fix it.
- **That difference comes from where the check runs, not from the ontology.** The ontology was built before the AI saw
  anything, so the AI had no chance to work around the failure. A one-line check of the data in the Python setup,
  run at the same point, would do the same. I did not test this.
- **The fixes were equally small.** Each setup needed 4 changed lines of code, and both then scored almost perfectly
  again (Python 0.98, ontology 1.00).

Details: [Experiment 3 write-up](exp3/README.md), [pre-registration](exp3/PREREG_EXP3.md).

### Cross-model re-run: does it hold with other models?

**Setup.** All three experiments used one model, and Experiments 2 and 3 ended at a ceiling. So I re-ran all three,
unchanged, with five other models: one small model on my laptop (Llama 3.2 3B, via Ollama) and four hosted models
(Llama 3.1 8B, Mistral Small 3.2 24B, Qwen 2.5 72B and GPT-4o-mini, via OpenRouter). Same questions, prompts, tools,
scoring and primary tests; only the model changed. Every exam question was asked three times and the scores averaged.
I pre-registered the study first, and a mid-study change of models was pre-registered as an amendment before any of
the new models had answered. Because there are 15 tests (5 models × 3), a single result counts only if at least 2 of
the 5 models point the same way.

**Results** (pre-registered primary tests; bold = the confidence interval excludes zero):

| Test | Llama 3B | Llama 8B | Mistral 24B | Qwen 72B | GPT-4o-mini | Verdict |
|---|---|---|---|---|---|---|
| Exp 1: ontology vs code + manual (C − B+) | +0.08 | +0.08 | +0.04 | **+0.14** | **+0.25** | ontology better (2 of 5) |
| Exp 2: ontology rules vs prose (C2 − B+) | 0.00 | **+0.43** | +0.02 | **+0.46** | **+0.41** | ontology better (3 of 5) |
| Exp 3: ontology vs equivalent code (C3 − B3) | +0.01 | +0.10 | **−0.13** | −0.05 | −0.02 | no difference (1 of 5, tentative) |

Mean scores, next to Haiku 4.5's (Exp 1 on the reasoning questions, Exp 2 on failure and rule questions, Exp 3 on
cross-source questions; AI alone in Exp 3 on the two smaller companies only):

| Model | Exp 1: A / B+ / C | Exp 2: B+ / B++ / C2 | Exp 3: A3 / B3 / C3 |
|---|---|---|---|
| Haiku 4.5 (Experiments 1-3) | 0.77 / 0.94 / 0.94 | 0.97 / 1.00 / 1.00 | 0.47 / 1.00 / 1.00 |
| Llama 3.2 3B (local) | 0.19 / 0.03 / 0.11 | 0.04 / 0.27 / 0.04 | 0.46 / 0.15 / 0.16 |
| Llama 3.1 8B | 0.18 / 0.14 / 0.21 | 0.14 / 0.46 / 0.57 | 0.28 / 0.29 / 0.39 |
| Mistral Small 3.2 24B | 0.43 / 0.50 / 0.54 | 0.62 / 0.82 / 0.63 | 0.37 / 0.80 / 0.67 |
| Qwen 2.5 72B | 0.14 / 0.61 / 0.75 | 0.54 / 0.94 / 1.00 | 0.51 / 0.97 / 0.92 |
| GPT-4o-mini | 0.42 / 0.28 / 0.53 | 0.48 / 0.91 / 0.89 | 0.39 / 0.88 / 0.86 |

- **The ceilings broke, and the main result held.** With room to differ, no model did reliably better with the ontology
  than with code carrying the same knowledge (Experiment 2's B++ and Experiment 3's B3). Mistral did reliably worse
  with it, mostly because a third of its SPARQL queries failed to parse. Counting Haiku, that is six models.
- **Against prose, the ontology helped the more capable models.** Qwen and GPT-4o-mini gained in Experiment 1, and
  three models gained a lot in Experiment 2 (+0.41 to +0.46). In Experiment 2 the precomputed Python helpers (B++)
  gave about the same gain, so this is the gain from precomputed definitions, as with Haiku, not from the ontology form.
- **For the smallest models, the tools were the obstacle.** Llama 3B produced a usable answer only 18-39% of the time
  when it had to write Python or SPARQL, so it scored better reading the raw data alone (0.46 against 0.15-0.16 in
  Experiment 3). Llama 8B gained nothing from either resolved form over reading the raw sources.
- **One of my predictions was wrong.** I expected the ontology to do worse than code + manual in Experiment 1 for the
  smaller models, because SPARQL is harder to write than Python. It came out positive or flat for all five.
- **Caveat on "AI alone":** Qwen often answered Experiment 1's AI-alone questions with a bare list instead of the
  required answer format, so those answers scored 0 under the pre-registered rules (36% parsed). Its large gap over
  the AI alone there (+0.60) is mostly a formatting failure, not a reasoning one.
- **Repeats:** the local model gave identical answers on all three repeats; the hosted models varied, which is why
  every score is an average of three.

Details: [pre-registration](crossmodel/PREREG_CROSSMODEL.md), [log](crossmodel/LOG.md).

### Experiment 4: real data, imperfect matching

**Setup.** Experiments 1-3 used made-up companies on which both setups matched every entity perfectly. Experiment 4
uses three real New York City datasets about the same public schools (the school locations list, a demographic
snapshot and a building capacity report, 2018-19), produced by different offices, so a school's name differs between
them: "Sunset Park Prep" in one is "I.S. 821 - K" in another. The city's own ID crosswalk serves as the hidden answer
key. Buildings play the part of datacenters: "If building M064 closes, how many students in grades 6 to 8 attend the
schools that have no other building?" Both setups take their links from the same matching rules, which made no wrong
link and found 97-100% of them, so they hold exactly the same knowledge; a separate set of questions involves the
schools the rules missed. Three models (Haiku 4.5, GPT-4o-mini, Qwen 2.5 72B) answered every exam question twice.

**Results** (pre-registered; a direction counts if at least 2 of 3 models show it):

| Test | Haiku 4.5 | GPT-4o-mini | Qwen 2.5 72B | Verdict |
|---|---|---|---|---|
| H1: ontology − Python glue, clean questions | 0.000 | **−0.243** | **−0.089** | ontology worse (2 of 3) |
| H2: ontology − Python glue, silent-error rate on questions with a matching error | 0.000 | +0.200 | +0.050 | no difference |
| H3 (exploratory): questions outside the built-in vocabulary | −0.083 | +0.117 | −0.133 | no consistent direction |

- **The ontology lost on query writing, not knowledge.** With identical knowledge, GPT-4o-mini's ontology programs
  often failed to run or listed a school as its own neighbour, and Qwen's often found nothing; their Python programs
  were nearly perfect. Haiku was perfect with both.
- **Matching errors became silent wrong answers.** Where the shared rules had missed a school, 40-60% of answers
  were wrong with either form, and in 240 such answers not one model added a caveat, although the unmatched records
  were one call away.
- **Real data was more resolvable than I expected.** Equal enrolment across sources did most of the matching; the
  misses were schools some offices count and others do not (charter schools, special-education programmes).

Details: [Experiment 4 write-up](exp4/README.md), [pre-registration](exp4/PREREG_EXP4.md), [log](exp4/LOG4.md).

### Exploratory: what the nulls rule out, and where the errors come from

These analyses were **not pre-registered**; they re-read the committed results (notebook, section 13), comparing the
ontology with code carrying the same knowledge in every study.

- **Only one tie is a proven equivalence.** In Experiment 1 the ontology and documented code are equal within about
  ±0.05, and a real difference of about 0.08 would almost surely have been seen. The perfect-score ties of
  Experiments 2 and 3 prove nothing either way, and elsewhere the intervals are too wide to call the forms equal.
- **Pooled across the nine cleanest model runs, the ontology form is slightly worse:** −0.042 [−0.082, −0.003]. The
  effect varies a lot by model (I² ≈ 0.75): near zero for models that write SPARQL well, negative for those that do
  not.
- **Experiment 4's accuracy is almost exactly r × q**, where r is how often the shared matching layer is right and q
  how often the model's program reproduces the tools' answer. The ontology only ever lowered q (GPT-4o-mini: 0.63
  against 0.99); r, the bigger lever, belongs to the matching layer both forms share.

---

## What this means for ontologies

The usual pitch for ontologies in the age of AI goes like this: write down your business formally, in the standard
languages, and AI will reason about it more reliably. These experiments do not support that version of the claim.
In every head-to-head comparison where the same knowledge was available in another form, the formal ontology tied,
or, on real data in Experiment 4, did worse for two of three models, because they wrote queries less reliably than
Python.

But three things clearly did matter, and they are all things an ontology is *supposed* to provide.

### 1. Sorting out what things are, before the AI sees anything

When two systems call the same service by different names, and some of their records are stale or contradictory, the
AI reading both raw sources scored 0.47 on Experiment 3's exam questions. When the identities and conflicts were
resolved first, by a program applying a clear rulebook, it scored 1.00. The lesson: **an AI model is a poor
place to do data cleaning and matching. A layer in front of it that has already done that work is a very good one.**

The flip side showed up on real data in Experiment 4: when that layer gets a match wrong, the AI repeats the error
with full confidence. Every model, in either form, passed matching mistakes on without a word of warning, even with
the list of unmatched records one call away. **Checking the matching has to be part of the layer, not left to the
AI.**

### 2. Defining important ideas once, in a form a computer can execute

Ideas like "this service is down if any database it relies on is lost" caused most of the AI's mistakes when it had to
re-derive them from a written explanation every time. When those ideas were computed in advance and offered as a
simple lookup ("which services are down if Frankfurt fails?"), the mistakes disappeared, and the AI needed about a
fifth of the text and a quarter of the time to answer. **Definitions that are executable and shared beat definitions
that are only described.**

### 3. The format does not matter; the work does

Python code and an RDF/OWL ontology carrying the same resolved facts and the same executable definitions performed
identically on synthetic data, and on real data the ontology did worse for two of three models. The ontology version
also took more code to build: in Experiment 3, 201 lines of conversion, rules and schema against 83 lines of Python
for exactly the same behaviour; in Experiment 4, 179 lines against 75, in the same build time. When the data and a
definition changed, both needed the same small fix (4 lines of code each). The one real difference was how they broke
before the fix: the ontology failed loudly, while the AI patched around the Python failure and gave silently wrong
answers. That came from where the failure was caught, not from the ontology format.

### The bottom line

The value of an ontology for AI is **operational, not logical**. What helps is a single, trusted layer that:

1. **resolves** what things are across every source system,
2. **computes** what they mean, using definitions written once and reused everywhere, and
3. **hands the AI a small, stable vocabulary** of things it can look up and act on.

Formal standards like RDF and OWL are one way to build that layer. On these tasks they were neither better nor cheaper
than ordinary code. The future of ontologies, on this evidence, is less about formal logic and more about building that
operational layer well.

---

## What these experiments cannot tell you

- **Mostly synthetic data.** Experiments 1-3 use generated companies. Experiment 4 uses real data, but from one city
  and one domain, chosen because an official ID crosswalk made an exact answer key possible; messier domains have
  none.
- **Few models, none at the frontier.** Experiments 1-3 used Haiku 4.5; the re-run added five models up to Qwen 2.5
  72B and GPT-4o-mini, and Experiment 4 used three. A much stronger model might behave differently.
- **One run per question** in Experiments 1 and 2 with Haiku, three in Experiment 3 and in the cross-model re-run,
  two in Experiment 4. Small differences could be noise.
- **I built everything.** I wrote the generator, the questions, the answer key and every tool the AI setups used.
  That makes it easier to keep the comparisons fair, but it also means the questions fit the tools by construction.
- **Small numbers.** Each experiment has a few dozen exam questions, so breakdowns by size or question type are
  exploratory.
- **The cost of building an ontology is only partly measured**: lines of code throughout, build time only in
  Experiment 4.

Each experiment's write-up lists its own limitations in full.

---

## Related work

**AI models combined with knowledge graphs and ontologies.** [Pan et al. (2024)](https://arxiv.org/abs/2306.08302),
*Unifying Large Language Models and Knowledge Graphs: A Roadmap* (IEEE TKDE), surveys the ways the two are combined.
The closest work to these experiments is the data.world benchmark
([Sequeda, Allemang and Jacob, 2023](https://arxiv.org/abs/2311.07509)) and its follow-up
([Allemang and Sequeda, 2024](https://arxiv.org/abs/2405.11706)), which found large accuracy gains from a knowledge
graph over a raw SQL database. As I read it, that comparison changes the form and the knowledge at once: the
knowledge-graph side carries a business ontology the SQL side does not have. My experiments hold the knowledge equal and
change only its form, and then the advantage disappears. GraphRAG
([Edge et al., 2024](https://arxiv.org/abs/2404.16130)) uses a graph for a different purpose, summarising large text
collections, and is not tested here.

**AI models writing SPARQL.** [Diallo, Reyd and Zouaq (2024)](https://arxiv.org/abs/2304.07772) (IEEE Access), in a
comparison of neural approaches to SPARQL generation, found that large language models fell short of the desired
results, and
[Meyer et al. (2024)](https://arxiv.org/abs/2409.05925) found that the best models fix syntax errors easily but often
fail to write semantically correct SELECT queries. That matches what I saw: the ontology setups lost when models had
to write the query logic themselves (Experiment 1's region-failure queries, Experiment 4's GPT-4o-mini and Qwen).

**How the experiments were evaluated.** Pre-registration follows
[Nosek et al. (2018)](https://doi.org/10.1073/pnas.1708274114), *The preregistration revolution* (PNAS); the paired
bootstrap confidence intervals follow the practice discussed by
[Dror et al. (2018)](https://aclanthology.org/P18-1128/), *The Hitchhiker's Guide to Testing Statistical Significance
in Natural Language Processing* (ACL); and the memorisation check in Experiment 4 answers the contamination risk raised
by [Sainz et al. (2023)](https://aclanthology.org/2023.findings-emnlp.722/), *NLP Evaluation in trouble* (Findings of
EMNLP).

---

## Future work

With Haiku, the first three experiments could not separate the conditions, mostly because both arms were given
perfect knowledge and hit a ceiling. The cross-model re-run moved the ceiling by changing the model, and Experiment 4
added real data, imperfect matching and questions outside the built-in vocabulary; neither found an advantage for the
ontology. What is still open:

- **An ontology without a query language.** In Experiment 4 the ontology arm was a Python program, but the models still
  wrote SPARQL inside it, and that is where they failed. An arm that reads the same graph through typed Python objects
  would separate the knowledge form from query-language fluency.
- **Error detection built into the layer.** No model used the list of unmatched records. Test a layer that refuses or
  flags answers touching an unmatched record, in code and as ontology constraints (for example SHACL).
- **Matching without an answer key.** Domains where no official crosswalk exists, scored on a hand-labelled sample.
- **A larger maintenance test (H2 of Experiment 3)**, with more changes, made by someone other than the person who
  built the artifacts.

As with the earlier experiments, any of this would be pre-registered before a single exam question is run.

---

## Glossary

| Term | Meaning |
|---|---|
| **LLM** | Large language model: the kind of AI behind chat assistants |
| **Ontology** | A machine-readable dictionary and rulebook describing what exists in a domain and how it relates |
| **RDF / OWL** | Standard formats for writing ontologies |
| **SPARQL** | The query language used to ask questions of an RDF ontology |
| **Grounding** | Giving an AI real, structured information to work from |
| **Blast radius** | Everything that is affected when one part of a system fails |
| **Replica** | A backup copy of a service or database, often in another datacenter |
| **SLA** | Service-level agreement: a contract promising customers a level of availability |
| **CMDB** | Configuration management database: a company's inventory of its IT systems |
| **Entity resolution** | Working out that different names in different systems refer to the same real thing |
| **F1 score** | A 0-to-1 score for list answers that rewards finding all the right items and penalizes wrong ones |
| **DEV / TEST** | Practice questions (used to fix bugs) and exam questions (run once, at the end) |
| **Pre-registration** | Writing down and locking the analysis and success criteria before seeing the exam results |
| **Confidence interval** | A range of plausible values for a result; if it includes zero, the difference may be nothing |
| **Ceiling effect** | When scores are already near perfect, so no setup can show it is better |

---

## For technical readers

### Conditions, by experiment

- **Experiment 1:** A (LLM alone, graph in the prompt), B (Python sandbox over raw JSON), B+ (B plus prose schema
  documentation), C (SPARQL over an RDF graph with an RDFS/OWL schema, no reasoner).
- **Experiment 2:** B+ (prose definitions), B++ (prose plus Python helpers), C2 (ontology whose classes are
  materialized by SPARQL CONSTRUCT rules to a fixpoint before querying).
- **Experiment 3:** A3 (LLM alone, both exports in the prompt, two smaller graphs only), B3 (Python glue resolving
  entities, authority rules, stale records and definitions), C3 (the same resolution and definitions as an ontology
  with materialized rules). Primary test C3 − B3 with a cluster bootstrap by question text and graph seed, three
  repeats per question.
- **Experiment 4:** A4 (LLM alone, the three school exports in the prompt, District 1 only), B4 (a Python program over
  the exports with glue that applies the shared matching rules and every definition), C4 (a Python program over an RDF
  graph built from the same matches, definitions materialized by SPARQL rules, queried with rdflib). Primary tests
  C4 − B4 on F1 (clean questions) and on the silent-error rate (exposed questions), per-question paired bootstrap at
  97.5%, two repeats per question, three models; a direction counts if at least 2 of 3 models show it.

### Repository layout

```
exp1/                    Experiment 1 (frozen): ontology vs code vs LLM alone
  README.md              write-up        PREREG.md        pre-registration     PROMPT_LOG.md   tuning log
  ADDENDUM.md            post-freeze note on what the ontology was asked to do
  gen.py truth.py questions.py llm.py sandbox.py common.py run_*.py score.py plots.py schema.ttl
  data/ results/         graphs, questions, answer key; raw responses, scores, figures
exp2/                    Experiment 2 (frozen): executable definitions, ontology rules vs Python helpers vs prose
  README.md PREREG_EXP2.md LOG.md EFFORT.md
  gen2.py helpers.py rules.py ontology2.ttl docs.py questions2.py run2.py score2.py + checks
  data/ results/
exp3/                    Experiment 3 (complete): two conflicting sources, changing definitions
  README.md PREREG_EXP3.md LOG3.md EFFORT3.md
  gen3.py truth3.py questions3.py glue.py to_rdf3.py rules3.py ontology3.ttl docs3.py run3.py score3.py analyze3.py
  data/ results/         cmdb_*.json, monitoring_*.json, questions.json, rdf/, h2/; raw responses
  data/hidden/           canonical graphs, entity-resolution keys, answer keys (never shown to any condition)
  h2/                    H2 change test: make_h2.py run_h2.py verify_h2.py, edited artifacts, results
crossmodel/              re-run of Experiments 1-3 with five other models
  PREREG_CROSSMODEL.md LOG.md
  ollama_llm.py openrouter_llm.py   drop-ins for exp1's llm.call (local Ollama, hosted OpenRouter)
  run_crossmodel.py score_crossmodel.py run_all.ps1 run_hosted.ps1
  results/               raw responses per model, experiment, condition and repeat; run logs
exp4/                    Experiment 4: real NYC school data, imperfect matching, three models
  README.md PREREG_EXP4.md LOG4.md DESIGN.md
  fetch4.py key4.py truth4.py questions4.py match4.py glue4.py to_rdf4.py ontology4.ttl rules4.py
  docs4.py run4.py score4.py analyze4.py verify4.py verify_match4.py test_run4.py
  data/                  raw snapshot, exports per slice, questions, rdf/; data/hidden/ crosswalk, key, answers
  results/               raw responses per model, condition, repeat and split; analysis_test.txt
notebook/                research notebook across experiments; summary_ci.png
tools/                   verify_frozen.py, run_exp2_check_docs.py, summary_figure.py
REPORT.md                consolidated technical report on all the studies
pyproject.toml           dependencies; makes exp1's shared modules importable everywhere
```

Experiments 2-4 reuse Experiment 1's modules (`truth`, `llm`, `sandbox`, `score`, ...) unmodified;
`pip install -e .` puts `exp1/` on the import path.

### Setup and reproduce

Requires Python 3.11 or later (`requires-python = ">=3.11"` in `pyproject.toml`).

**Verify the results without any API calls.** Every check and analysis below runs offline, from the committed data
and results:

```
python tools/verify_frozen.py                    # every pre-registered file hash, all experiments
python exp1/test_score.py                        # exp1 scorer tests
python exp1/test_harness.py                      # exp1 offline harness tests
python exp2/verify_defs.py                       # exp2 helpers and rules reproduce ground truth
python tools/run_exp2_check_docs.py              # exp2 definitions present in every condition's docs
python exp2/test_run2.py                         # exp2 offline harness tests
python exp3/truth3.py                            # exp3 exports consistent with the hidden canonical graph
python exp3/verify3.py                           # exp3 glue and rules match the key and ground truth
python exp3/test_run3.py                         # exp3 docs check, hidden-data guard, offline reproduction
python exp3/h2/verify_h2.py                      # exp3 H2 edited artifacts reproduce the new ground truth
python exp4/verify_match4.py                     # exp4 matching rules against the hidden key
python exp4/verify4.py                           # exp4 glue and rules agree on every question
python exp4/test_run4.py                         # exp4 offline harness checks

python exp1/score.py test                        # exp1 tables and the paired bootstrap
python exp2/score2.py test                       # exp2 cluster and per-question bootstraps
python exp3/analyze3.py                          # exp3 pre-registered TEST analysis
python crossmodel/score_crossmodel.py --model qwen/qwen-2.5-72b-instruct --exp 3   # cross-model, per model and experiment
python exp4/analyze4.py --split test             # exp4 pre-registered TEST analysis
python tools/summary_figure.py                   # the summary figure; checks every CI against the write-ups
```

**Setup on macOS / Linux:**

```
python -m venv .venv
.venv/bin/pip install -e ".[notebook]"
export ANTHROPIC_API_KEY=...                     # only needed for new model calls
```

**Setup on Windows (PowerShell):**

```
python -m venv .venv
.venv\Scripts\pip install -e ".[notebook]"
$env:ANTHROPIC_API_KEY="..."                     # only needed for new model calls
```

Every model call is cached on disk (`exp1/cache/`, git-ignored), keyed by condition, model, prompt and token limit,
so re-runs of completed experiments cost nothing. Raw responses for every question are in each experiment's
`results/`.

### Integrity

- **Pre-registration before TEST:** `exp1/PREREG.md`, `exp2/PREREG_EXP2.md` and `exp3/PREREG_EXP3.md` were committed
  before their TEST runs and list file hashes; `tools/verify_frozen.py` checks them. The hashes were taken on
  Windows, where Git may rewrite line endings on checkout, so the checker also accepts the LF and CRLF forms of each
  file and reports which matched.
- **Frozen tags:** `exp1-final` and `exp2-final` mark Experiments 1 and 2 exactly as reported; Experiment 3's
  frozen files are hashed in `exp3/PREREG_EXP3.md`.
- **Logged changes:** every prompt, question, harness and post-run change is logged with its reason
  (`exp1/PROMPT_LOG.md`, `exp2/LOG.md`, `exp3/LOG3.md`, and [PROGRESS.md](PROGRESS.md) for every commit). Moving
  Experiment 1 into `exp1/` on 2026-10-19 changed no content and no result, number or decision rule.
- **Model and run dates:** `claude-haiku-4-5-20251001` (set in `exp1/llm.py`) at temperature 0 throughout. TEST
  results were committed on 2026-10-08 (Experiment 1), 2026-10-16 (Experiment 2) and 2026-10-21 (Experiment 3, TEST
  run from 2026-10-20; H2 from 2026-10-20 to 2026-10-21, per `exp3/LOG3.md`), per [PROGRESS.md](PROGRESS.md).
- **Cross-model re-run:** pre-registered in `crossmodel/PREREG_CROSSMODEL.md` (committed 2026-11-06, a few minutes
  after the TEST run started, as logged), amended on 2026-11-08 before any hosted model answered; its code is hashed
  and checked by `tools/verify_frozen.py`. TEST ran from 2026-11-06 to 2026-11-19. The local model is the 4-bit Ollama
  build identified by its digest; hosted calls record the host that answered. Every stop, restart and deviation is in
  `crossmodel/LOG.md`.
- **Experiment 4:** pre-registered in `exp4/PREREG_EXP4.md` (committed 2026-12-13, after the DEV pilot and before any
  TEST call), with the hashes of 38 files (code, data snapshot, key, questions, exports, graphs) checked by
  `tools/verify_frozen.py`. TEST ran on 2026-12-13. One deviation is logged in `exp4/LOG4.md`: stopping the runs once
  restarted them in the background, so 949 answers were saved twice; the first saved answer counts and the others are
  archived.
- **Cost:** Experiment 1 $3.08, Experiment 2 $0.84, Experiment 3 $4.07 (DEV pilot $0.68, TEST $2.22, H2 $1.17); $7.99 in
  total. Cross-model re-run: $4.23 in OpenRouter charges recorded with the saved answers (the local model is free).
  Experiment 4: $6.58 (memorisation check and DEV $1.19, TEST $5.39, of which $2.11 duplicates).

---

## License

- **Code** (every `.py` file, the ontologies and rules, the run scripts): [MIT](LICENSE).
- **Text, figures and results** (the write-ups, logs, report, notebook, questions, answer keys and recorded model
  answers): [CC BY 4.0](LICENSE-CC-BY-4.0). You may share and adapt them with attribution.
- **Experiment 4's source data** comes from [NYC Open Data](https://opendata.cityofnewyork.us/) and stays under the
  city's terms of use; the snapshot in `exp4/data/` is included so the results can be checked.
