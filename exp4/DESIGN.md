# Experiment 4: real data, imperfect resolution (design draft)

Status: **superseded by [PREREG_EXP4.md](PREREG_EXP4.md)**, which is binding; this file records how the design
evolved. Later changes (the H3 stratum, prompt v2, `g.records`, 2 TEST repeats) are in LOG4.md and the PREREG.

## Why this experiment

Experiments 1-3 used synthetic data, and in every head-to-head test the ontology tied with code carrying the same
knowledge. Two things they could not test:

1. **Imperfect entity resolution.** In Experiment 3 both resolving setups matched entities perfectly by construction,
   so the test hit a ceiling. Real data cannot be matched perfectly.
2. **Real mess.** A generator only produces the mess I thought of.

Experiment 4 uses real NYC public-school data, where the city keeps an official ID crosswalk. I hide the IDs from
every condition and use them only to compute the answer key, as Experiment 3 did with `data/hidden/`.

## Data (frozen snapshot, school year 2018-19)

Downloaded once by `fetch4.py` on 2026-12-13, with sha256 hashes in `data/raw/MANIFEST.json`.

| Source | NYC Open Data | Rows | What it says | Its own IDs (hidden from the AI) |
|---|---|---|---|---|
| School Locations 2018-19 | `9ck8-hj3u` | 1,941 | each school's name, address, building, district | location code, state BEDS code |
| Demographic Snapshot | `c7ru-d68s`, 2018-19 rows | 1,830 | each school's enrolment by grade, gender, ethnicity, needs | DBN |
| Capacity and Utilization | `gkd7-3vk7`, snapshot of 2019-12-18 | 3,078 | each school organisation's enrolment and capacity **per building** | org ID (= location code) |
| *Crosswalk (hidden)* | `wg9x-4ke6` (2019-20 Locations) | 2,190 | DBN, location code and BEDS side by side | used only for the answer key, in `data/hidden/` |

**Why 2018-19:** the Capacity snapshot dated 2019-12-18 reports 2018-19 enrolment: its totals equal the 2018-19
demographic totals for 1,456 of 1,671 schools, and the 2019-20 totals for only 33. All three sources are therefore
taken from 2018-19, so capacity and enrolment questions refer to one school year.

**Answer key:** the 2018-19 Locations list carries the state BEDS code but no DBN; the 2019-20 list carries BEDS, DBN
and location code side by side. Through it, 1,815 of 1,880 Locations schools, 1,807 of 1,830 demographic rows and
1,699 of 1,802 Capacity organisations link exactly to one canonical school; 1,689 schools appear in all three.
Building codes (`X410`) appear in both Locations and Capacity and stay visible (decided below).

**Measured mess (from the snapshot, before any design choice):**

- **Names barely match between Locations and Capacity:** 118 of 1,698 exact matches (case ignored). Capacity uses
  short forms ("FORT HAMILTON HS - K"), and some schools have no word in common across the two: "The Math & Science
  Exploratory School" is "I.S. 447 - K"; "Sunset Park Prep" is "I.S. 821 - K".
- **Locations and Demographics mostly agree** (1,753 of 1,805 exact names), but 127 demographic names are cut at 50
  characters ("Gregorio Luperon High School for Science and Mathe"): one link is easy, one is hard.
- **Records without a counterpart:** 65 Locations schools, 23 demographic rows and 103 Capacity organisations have no
  entry in the crosswalk; the questions are built only on schools the key covers, and the docs say what to do with
  the rest.
- **Schools in several buildings:** 300 Capacity organisations span more than one building (annexes, campuses), the
  real counterpart of the replicas in Experiments 1-3. 9 schools' primary building in Locations is not among their
  buildings in Capacity (sources disagree).
- **Shared buildings:** 1,333 buildings; one building houses 14 schools.
- **Duplicates:** 61 Locations rows repeat a school.
- **A simple name matcher** (normalised words plus school numbers) links 83% of Capacity organisations to the right
  school with building codes visible, 84% with them hidden: resolution is imperfect either way.

**Graph sizes** (schools in the 2018-19 list), close to Experiments 1-3's three sizes: District 1 (34), District 10
(104) and the Bronx (467, Districts 7-12).

## The task: building blast radius

The infrastructure question carries over directly: buildings are the regions, schools are the services, and students
are the customers.

Built by `questions4.py` (questions in `data/questions.json`, answers in `data/hidden/answers.json`), from the
definitions in `truth4.py`. 90 questions: per slice 18 TEST and 12 DEV, split once with a fixed seed.

| Kind | Scope | Example | Sources needed |
|---|---|---|---|
| `displaced_band` | cross | If building M064 closes, how many students in grades 6 to 8 attend the schools that have no other building where they have students? | Capacity + Demographics |
| `displaced_ell` | cross | ... how many English language learners attend those schools? | Capacity + Demographics |
| `displaced_category` | cross | ... which of those schools are classified as "Elementary" in the school locations list? | Capacity + Locations |
| `still_housed` | cross | If the primary building of "P.S. 064 Robert Simon" closes, does that school still have students in another building? | Locations + Capacity |
| `cohabitants` | cross | Which other schools have students in a building where "Earth School" (demographic snapshot) has students? | Demographics + Capacity |
| `bldg_students` | control | How many students are enrolled in building M064? | Capacity |
| `primary_count` | control | How many schools in the school locations list have building M064 as their primary building? | Locations |

Two strata:

- **Clean** (H1), per slice: 3 TEST and 2 DEV of each cross kind, and 3 TEST and 2 DEV controls (45 cross and 9
  control TEST questions in all).
- **Exposed** (H2), drawn afterwards with its own seed so the clean questions did not change: cross questions whose
  building or school involves at least one school the shared matcher misses (judged against the hidden key, chosen by
  involvement before knowing whether the answer changes). Bronx 3 TEST and 1 DEV per cross kind, District 10 1 TEST
  per kind: 20 TEST and 5 DEV. Added because the matcher turned out almost perfect (see Entity resolution below), which
  left only 1 clean TEST question with a matching error to study.

Every question's hidden answer records which missed schools it involves.

Only buildings and schools whose truth the key fully covers are used. The cross questions need
exactly the hard link: in building M064 the Capacity rows say "I.S. 839 - M" and "P.S. 364 - M", which the other two
sources call "Tompkins Square Middle School" and "Earth School".

Definitions, written once in the docs as in Experiments 2-3 (`truth4.py` holds the exact rules): *has students in a
building* (a Capacity row with enrolment above 0; otherwise the Locations primary building), *displaced* (no other
building with students), *enrolment* and *grade bands* (Demographics). Authority rules: Locations decides a school's
name, category and primary building; Capacity decides which buildings a school uses and building enrolment;
Demographics decides school enrolment and its breakdowns. Set answers are scored by school, accepting any name the
school carries in any source; a name that two schools share (two charter names cut at 50 characters) counts as wrong.

## Conditions (proposed)

| Code | What the model gets |
|---|---|
| **A4** | the three raw sources in the prompt, District 1 only (budget; District 10's prompt would be ~38k tokens) |
| **B4** | writes a Python program over the exports with `glue4.py`: the shared matching rules plus every definition |
| **C4** | writes a Python program over `graph.ttl` with rdflib: the rows as RDF records linked by **the same matching rules** (`to_rdf4.py`), with the definitions materialized by SPARQL rules (`ontology4.ttl`, `rules4.py`) |

B4 and C4 run in the same sandbox with the same retry budget (one retry, on errors only); only the knowledge form
differs. Unlike Experiments 1-3, C is a program, not one SPARQL query: a one-query C could not check for unlinked
records before answering while B could, which would fix H2's winner by the harness. Any condition may add a line
starting with `CAVEAT:` (in its reply or program output) when it finds missing or unlinked data.

Both setups take their links from `match4.py`, because SPARQL cannot reasonably express the fuzzy matching; they differ
only in how the knowledge is held and derived. `verify4.py` checks that they give the same answer to every question
(they do, on all 115) and where both differ from the truth (10 of the 25 exposed questions, 8 of 20 TEST, each
involving a matcher miss; none of the clean questions).

The matching rules (name normalisation, number extraction, matching within a building) are written once, used by
both B4 and C4, and scored against the hidden key **before** any model call. Their known error rate is part of the
design, not a bug: both setups inherit the same mistakes.

### Entity resolution (built and scored)

`match4.py` reads only the exports. Repeated Locations rows are grouped; Demographics link by exact or 50-character-cut
name; Capacity organisations link one to one within their buildings, scored on school number, shared words, school type
and equal enrolment (threshold 1.5; weights set before scoring). Scored once against the hidden key
(`verify_match4.py`): **no wrong links**, recall 100% / 98% / 97% for Demographics and 97% / 98% / 97% for Capacity in
D1 / D10 / BX. The misses are mostly charter schools and District 75 programmes that appear only in Capacity. No change
was made after scoring; later changes are limited to bugs, each logged.

## Hypotheses (proposed)

- **H1 (accuracy):** C4 − B4 on cross-source questions. Given Experiments 1-3 and the cross-model re-run, I expect a
  tie; the point is to check whether the tie survives real data and imperfect matching.
- **H2 (error propagation, new):** on the exposed stratum, how resolution errors turn into wrong answers, and whether
  either setup surfaces them (flags an unmatched school, reports an inconsistency) instead of answering silently.
  Experiment 3's H2 suggested this depends on where checks run; here it is measured on 20 TEST questions instead of
  two edits. The exact H2 measure is fixed in the pre-registration.
- **H3 (outside the vocabulary, new):** questions the glue and the rules were not written for (for example a
  breakdown by grade band), to test whether either form generalises.

## Integrity

- The hidden key (`data/hidden/`) is never read at runtime by any condition; the scorer and truth code read it.
- The DEV/TEST split is fixed by question before any model call; prompts get at most 3 clarity-only iterations per
  condition, each logged.
- **Memorisation check before DEV:** ask each model, with no data, for facts the questions need (a school's building
  or enrolment). Questions the model can answer from memory are reported separately.
- The B4 and C4 artefacts get the same information and effort; I log line counts, fix counts and review time for each.

## Decisions (2026-12-13)

1. **Models:** Haiku 4.5 (continuity with Experiments 1-3), GPT-4o-mini and Qwen 2.5 72B (which separated the
   conditions in the cross-model run). Dry run (`run4.py --dry-run`, TEST 3 repeats, DEV 1): 2,088 calls, **$5.35
   expected, $8.58 with the 1.6× correction** (Haiku $3.28, GPT-4o-mini $0.77, Qwen $1.30). Budget cap $9.
2. **Building codes stay visible.** Both real sources carry them; hiding them barely changes school matching (83% vs
   84% with a simple matcher) but turns building matching into guesswork, because Capacity has no building
   addresses, and it would leave each wrong answer with two possible causes. Not run as a second variant; listed
   under future work.
3. **Primary tests:** H1 and H2, with a correction for two tests; H3 exploratory. Any money left under the cap goes to
   more TEST questions rather than more variants.
4. **Year:** 2018-19 for all sources (see Data).

## Future work (not part of this experiment)

- **Building codes hidden**, as an exploratory variant on the two smaller slices: matching schools and buildings on
  names alone. Dropped from this experiment for the reasons in decision 2.
