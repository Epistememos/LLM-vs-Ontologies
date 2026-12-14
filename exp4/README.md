# Experiment 4: real data, imperfect resolution

Pre-registered in [PREREG_EXP4.md](PREREG_EXP4.md) before any TEST question was sent; every change, decision and
deviation is logged in [LOG4.md](LOG4.md); [DESIGN.md](DESIGN.md) records how the design evolved.

> Experiments 1-3 used synthetic data on which both setups resolved every entity perfectly. Here the data is real
> (New York City public schools, 2018-19), the matching between sources is imperfect, and three models answer:
> Haiku 4.5, GPT-4o-mini and Qwen 2.5 72B.

## Result

**On real data, the ontology never beat code carrying the same knowledge, and for two of the three models it did
worse.** Matching errors turned into silent wrong answers with both forms.

| Pre-registered test (TEST, 2 repeats) | Haiku 4.5 | GPT-4o-mini | Qwen 2.5 72B | Across models |
|---|---|---|---|---|
| **H1** C4 − B4, F1, 45 clean cross-source questions (97.5% CI) | 0.000 [0.000, 0.000] | **−0.243 [−0.363, −0.134]** | **−0.089 [−0.178, −0.022]** | **C4 below B4** (2 of 3) |
| **H2** C4 − B4, silent-error rate, 20 exposed questions (97.5% CI) | 0.000 [0.000, 0.000] | +0.200 [0.000, +0.425] | +0.050 [0.000, +0.125] | no consistent direction |
| H3 (exploratory) C4 − B4, F1, 24 questions outside the built-in vocabulary (95% CI) | −0.083 [−0.208, 0.000] | +0.117 [−0.008, +0.263] | −0.133 [−0.342, +0.083] | no consistent direction |

A result counts only if it holds for at least 2 of the 3 models (pre-registered). H1 is contradicted for GPT-4o-mini
and Qwen, so the pre-registered reading is that the ontology form did worse. Dropping the questions a model answered
correctly closed-book changes nothing.

**Mean F1 on TEST** (repeats averaged; A4 on District 1 only):

| Model | Condition | clean | exposed | h3 | Caveat rate (all strata) |
|---|---|---|---|---|---|
| Haiku 4.5 | A4 AI alone | 1.000 | – | 1.000 | 0.04 |
| | B4 Python glue | 1.000 | 0.667 | 1.000 | 0.01 |
| | C4 Python + ontology | 1.000 | 0.676 | 0.917 | 0.00 |
| GPT-4o-mini | A4 | 0.525 | – | 0.542 | 0.92 |
| | B4 | 0.991 | 0.650 | 0.646 | 0.00 |
| | C4 | 0.723 | 0.443 | 0.763 | 0.02 |
| Qwen 2.5 72B | A4 | 0.772 | – | 0.792 | 0.42 |
| | B4 | 0.991 | 0.667 | 0.688 | 0.00 |
| | C4 | 0.926 | 0.626 | 0.554 | 0.00 |

## Setup

**Data.** Three city datasets describe the same schools, produced by different offices, plus the city's own ID
crosswalk as the hidden answer key:

| Source | NYC Open Data | What it says |
|---|---|---|
| School Locations 2018-19 | `9ck8-hj3u` | each school's name, address, primary building, category |
| Demographic Snapshot, 2018-19 rows | `c7ru-d68s` | enrolment by grade, English language learners, and more |
| Capacity and Utilization (2019-12-18) | `gkd7-3vk7` | each school's enrolment **per building**, building capacity |
| *Hidden crosswalk* | `wg9x-4ke6` | DBN, location code and state BEDS code side by side |

I first planned 2019-20, but the capacity report dated December 2019 turned out to hold 2018-19 enrolment (it equals
the 2018-19 totals for 1,456 of 1,671 schools and the 2019-20 totals for 33), so all three sources are 2018-19. The
conditions see the sources with every city ID removed. The mess is real: only 118 of 1,698 school names match exactly
between the locations list and the capacity report ("Sunset Park Prep" is "I.S. 821 - K"; in building M064 the
capacity rows say "I.S. 839 - M" and "P.S. 364 - M" for "Tompkins Square Middle School" and "Earth School");
demographic names are cut at 50 characters; 300 schools span several buildings; building rows also list clinics,
school safety and offices.

**Slices.** District 1 (34 schools), District 10 (101) and the Bronx (445).

**Task: building blast radius.** Buildings play the part of the regions in Experiments 1-3, schools the services and
students the customers: "If building M064 closes, how many students in grades 6 to 8 attend the schools that have no
other building where they have students?"

**Questions** (151; split once into DEV and TEST):

| Stratum | TEST | What it tests |
|---|---|---|
| clean | 54 (45 cross-source, 9 single-source controls) | 5 kinds that need the sources linked by name |
| exposed | 20 | cross-source questions involving a school the matching rules miss |
| h3 | 24 | logic neither setup computes: charter schools affected, largest displaced school, schools serving grade 12, schools whose primary building differs |

**Conditions.** All get the same documentation (the files, which source decides what, the definitions, the answer
format, and a `CAVEAT:` line for flagging missing or unlinked data).

| Code | What the model gets |
|---|---|
| A4 | the three exports in the prompt (District 1 only, for budget) |
| B4 | writes a Python program over the exports with a glue library (`glue4.py`) |
| C4 | writes a Python program over the ontology graph (`graph.ttl`) with rdflib and SPARQL |

**One shared matcher.** SPARQL cannot reasonably express fuzzy matching, so both setups take their links from the
same rules (`match4.py`: school number, shared words, school type, equal enrolment, one to one within a building).
Against the hidden key it made **no wrong links and found 97-100% of them**; the misses are mostly charter schools and
District 75 programmes. B4 and C4 therefore hold exactly the same knowledge: they give the same answer to all 151
questions when the definitions are applied by code (`verify4.py`), equal to the truth on every clean and h3 question,
and both wrong on 8 of the 20 exposed TEST questions.

**Unlike Experiments 1-3, C is a program, not one query.** A one-query C4 could not have checked for unlinked records
before answering while B4 could, which would have decided H2 by the harness. Both now write one Python program in the
same sandbox with the same retry budget.

## Descriptive findings (TEST)

**Why the ontology lost (H1).** The tools held the same knowledge, so the gap is in the programs the models wrote.
GPT-4o-mini's C4 answers failed in two ways: 10% of them were not parsed at all (SPARQL that did not run, variables
that were never bound), and on "which other schools share a building" it listed the school itself among its
neighbours in 12 of 18 answers (sometimes under two of its names), a filter the glue's methods make harder to forget.
Qwen's C4 losses sit on the same kind: 8 of 18 answers were empty or missed schools because its look-up by name found
nothing. Haiku wrote correct programs in both forms. This is the query-language effect Experiment 1 suspected, now
measured with the knowledge held equal.

**Silent errors (H2).** On the exposed questions the tools themselves give wrong answers, and every model passed them
on: B4's silent-error rate was 0.40 for all three models, C4's 0.40-0.60. In 240 B4 and C4 answers to exposed
questions, not one carried a caveat. The glue listed the unlinked rows (`g.unlinked()`) and the graph typed them
(`src:Unmatched`), but no model looked.

**Outside the vocabulary (H3).** No form was consistently better. C4 was much better at "schools serving grade 12"
(0.97 against 0.42-0.58 for GPT-4o-mini and Qwen), B4 at "largest displaced school" and "schools whose primary
building differs". Both did badly on "how many affected schools are charter schools" for GPT-4o-mini and Qwen (0.17):
they decided charter status from the school's name instead of the `managed_by_name` field that records it, with
either form. Haiku read the field.

**AI alone (A4, District 1).** Haiku answered every District 1 question correctly from the raw exports in the prompt.
GPT-4o-mini (0.53) and Qwen (0.77) did not, and GPT-4o-mini added a caveat to almost every answer, so its caveats
carried no information.

**Memorisation check.** Every question was also asked closed-book. Each model scored 0.11-0.13 overall, almost all
from the yes/no kind (0.50-0.70, where answering "no" matches the more common truth). On the other 95 questions each
model was right on one to three small counts ("how many schools list building X as their primary building") and
GPT-4o-mini half right on one list; nothing else.

## Interpretation

- **The form still does not help, and here it hurt.** With the same resolved knowledge, the ontology gave no
  advantage for any model, and two of three models did worse with it, because writing SPARQL correctly is harder for
  them than calling Python functions. On synthetic data in Experiments 2-3 the same gap was hidden by a ceiling.
- **Resolution is where both the value and the risk are.** Experiment 3 showed that resolving sources before the AI
  sees them is what makes answers right. Experiment 4 shows the other side: when the resolution is wrong, the error
  flows straight into a confident answer, in either form. A list of unmatched records was one call away and no model
  used it. Detecting resolution errors has to be built into the layer, not left to the model.
- **Real data was more resolvable than I expected.** Ordinary signals, above all equal enrolment across sources,
  linked 97-100% of rows with no wrong link. The hard cases were schools that some offices count and others do not
  (charter schools, District 75 programmes).

## Limitations

- **One city, one domain, one school year.** The schools data has an official crosswalk, which made an exact answer
  key possible; messier domains have none.
- **A matcher I wrote.** Both setups share it, so H1 compares forms, not matchers. A different matcher would change
  the exposed stratum.
- **Questions chosen after the DEV pilot.** The h3 stratum was added after DEV showed every model at the ceiling on
  clean questions. It was built by rule before any model saw it and pre-registered as exploratory, but it exists
  because of DEV. The exposed stratum was likewise added once the matcher proved almost perfect.
- **Two repeats** (the budget), where Experiment 3 and the cross-model run used three.
- **A4 on District 1 only**, so the AI-alone contrast covers 26 questions.
- **A deviation in the TEST run.** Stopping the runs once restarted them in the background, so 949 answers were
  saved twice; the first saved answer counts and the others are archived (LOG4.md). Which copy came first depends on
  timing, not on the answer.
- **C differs from Experiments 1-3** (a program over the graph instead of one SPARQL query), so C4 is not directly
  comparable with C, C2 and C3.

## Effort and cost

| | Build time | Code lines | Fixes after the first build |
|---|---|---|---|
| B4: `glue4.py` | about 1 h 30 | 75 | 1 |
| C4: `to_rdf4.py`, `ontology4.ttl`, `rules4.py` | about 1 h 30 | 179 (53 + 36 + 90) | 1 |
| shared: `match4.py` | – | 112 | – |

As in Experiment 3, the ontology took more than twice the code for the same behaviour. Code lines exclude blank
lines, comments and docstrings.

**Cost: $6.58** (memorisation check and DEV $1.19, TEST $5.39 of which $2.11 duplicates), under the $9 cap.

## Reproduce

```
python tools/verify_frozen.py              # every pre-registered hash, including Experiment 4's 38 files
python exp4/verify_match4.py               # matcher against the hidden key
python exp4/verify4.py                     # glue and rules agree on every question; where both differ from the truth
python exp4/test_run4.py                   # offline harness checks (no model calls)
python exp4/analyze4.py --split test       # the pre-registered analysis (output in results/analysis_test.txt)
python exp4/run4.py C4 --model openai/gpt-4o-mini --split test --repeat 1 --dry-run    # price a run
```

`fetch4.py` re-downloads the data (the live datasets change, so it would not reproduce the frozen snapshot); `key4.py`,
`questions4.py`, `to_rdf4.py` and `rules4.py` rebuild the exports, key, questions and graphs from the snapshot.

## Files

| File | What it does |
|---|---|
| `fetch4.py` | downloads and freezes the snapshot (`data/raw/`, crosswalk in `data/hidden/`) |
| `key4.py` | exports per slice with city IDs removed, and the hidden key |
| `truth4.py` | definitions and ground truth from the key |
| `questions4.py` | the 151 questions and their answers, in three strata |
| `match4.py`, `verify_match4.py` | the shared matching rules, and their score against the key |
| `glue4.py` | B4's glue library |
| `to_rdf4.py`, `ontology4.ttl`, `rules4.py` | C4's graph: conversion, schema, SPARQL rules |
| `verify4.py` | glue and rules against each other and the truth |
| `docs4.py`, `run4.py`, `test_run4.py` | documentation, harness, offline tests |
| `score4.py`, `analyze4.py` | scorer and pre-registered analysis |
| `results/` | every answer by model, condition, repeat and split; `duplicates/` archives the double-saved answers |
