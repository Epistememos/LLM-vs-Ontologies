"""run4.py - Experiment 4 harnesses for A4, B4 and C4 (prompt builders, execute paths, hidden-data guard).

Reuses exp1's pieces unchanged (llm.call, common.solve_with_retry, the sandbox runner, run_B's code extraction,
score.parse_answer) and exp3's hidden-data guard (copied). B4 and C4 both write one Python program, run in the same
sandbox with the same retry budget (one retry, on errors only); they differ only in what the program gets:
  B4  the three exports + glue4.py (and match4.py, which it imports)
  C4  graph.ttl, the materialized ontology graph (rdflib is available)
A4 gets the three exports in the prompt and answers directly (no retry), on D1 only.
Models: the default is exp1's Haiku 4.5; a model name with "/" goes to OpenRouter (crossmodel/openrouter_llm.py).
Repeats: repeat k > 1 uses its own cache key (for Haiku the condition tag "e4-<C>-r<k>"), so it bypasses the response
cache without changing temperature. Results: exp4/results/<model>/<C>_r<k>_<split>.jsonl, one record per line,
written as each answer arrives; a rerun skips questions already saved.
Run (from the repo root):
  python exp4/run4.py {A4,B4,C4} [--model M] [--slice D1|D10|BX|all] [--split dev|test] [--repeat k] [--dry-run]
"""
import argparse
import functools
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "exp1"), str(HERE), str(ROOT / "crossmodel")]

GUARD = r'''import sys as _sys, os as _os, re as _re
def _hidden_guard(event, args, _pat=_re.compile(r"[\\/]data[\\/]hidden([\\/]|$)", _re.I), _os=_os):
    if event in ("open", "os.listdir", "os.scandir", "glob.glob", "shutil.copyfile", "shutil.copytree") and args:
        p = args[0]
        if isinstance(p, (str, bytes, _os.PathLike)) and _pat.search(_os.path.abspath(_os.fsdecode(p))):
            raise PermissionError("data/hidden/ is not readable by any condition")
_sys.addaudithook(_hidden_guard)
del _sys, _os, _re
'''
exec(GUARD)  # noqa: S102  guard this harness process before anything else is imported

import anthropic  # noqa: E402
import common  # noqa: E402
import llm  # noqa: E402
import run_B  # noqa: E402
import sandbox  # noqa: E402
from docs4 import common as common_doc  # noqa: E402
from score import parse_answer  # noqa: E402

EXPORTS, RDF_DIR = HERE / "data" / "exports", HERE / "data" / "rdf"
GLUE, MATCH, ONTOLOGY = HERE / "glue4.py", HERE / "match4.py", HERE / "ontology4.ttl"
CONDITIONS = ("A4", "B4", "C4", "M4")  # M4: memorisation check (closed book, no data), not an experimental condition
SLICES = ("D1", "D10", "BX")
A4_SLICES = ("D1",)                  # budget: District 10's raw exports make a ~38k-token prompt (see LOG4.md)
PROMPT_VERSION = {"A4": 1, "B4": 2, "C4": 2}  # v2: clarity fix 1 of 3 (print with json.dumps), see LOG4.md
PATH_FIX = "import sys as _s; _s.path.insert(0, '.'); del _s\n"
CAVEAT_RE = re.compile(r"^[\s*_>#-]*CAVEAT\b", re.M)   # also **CAVEAT:**, - CAVEAT:, > CAVEAT -
llm._client = anthropic.Anthropic(timeout=120.0)

SPEC = ('{"answer_type": "<set|bool|number>", "answer": <value>}, where a "set" answer is a JSON list of school '
        'names as a source gives them (an empty list if nothing qualifies), a "bool" answer is true or false, and a '
        '"number" answer is a single number.')

A4_SYSTEM = """You answer questions about New York City public schools. The three exports are below.
{doc}

locations.json:
{loc}

demographics.json:
{dem}

capacity.json:
{cap}

End your reply with exactly one JSON object on its own line: {spec}"""

M4_SYSTEM = """You answer questions about New York City public schools in the 2018-19 school year from your own knowledge.
No data is provided. If you are not sure, give your best guess.
End your reply with exactly one JSON object on its own line: {spec}"""

PROGRAM = """Reply with one complete Python 3 program in a single ```python code block. It must compute the answer and print
as its last line of output the JSON object {spec}
Print it with json.dumps (JSON uses double quotes; a printed Python dict is not JSON).
Any CAVEAT: line may be printed by the program or written in your reply. The standard library, networkx and rdflib are
available. There is no network access and a {timeout} s time limit."""

B4_SYSTEM = """You answer questions about New York City public schools by writing a Python program.
The working directory holds locations.json, demographics.json, capacity.json, glue4.py and match4.py.
{doc}

Glue library. glue4.py already applies the rules and the definitions, and links the rows of the three exports to
schools with fixed matching rules (in match4.py); import it instead of re-implementing them:
    from glue4 import Schools4
    g = Schools4("locations.json", "demographics.json", "capacity.json")
    g.schools()                     # school IDs (e.g. "sch-S017")
    g.resolve(name)                 # school ID for any name any export gives it (KeyError if unknown or shared)
    g.names_of(s)                   # every name of a school, lower-cased
    g.name[s], g.category[s], g.primary_building[s], g.cap_name[s]   # dicts: locations name, category, ...
    g.demo[s]                       # dict of the school's demographic row (counts as int), or None
    g.buildings(), g.building_enrolment(b), g.building_capacity(b)
    g.buildings_of(s)               # buildings where the school has students
    g.schools_in(b)                 # schools with students in building b (affected if it closes)
    g.displaced_if_closes(b), g.schools_with_primary_building(b)
    g.enrolment(s), g.band(s, "elementary" | "middle" | "high")
    g.records(s)                    # every raw row linked to the school: {{"locations": [...], "demographics": ..., "capacity": [...]}}
    g.unlinked()                    # rows the matching rules could not link to any school
Each method implements the definition of the same name.

Sample rows (the files hold many more):
{sample}

""" + PROGRAM

C4_SYSTEM = """You answer questions about New York City public schools by writing a Python program.
The working directory holds graph.ttl: an RDF graph built from the three exports and described by the ontology below.
The rows of the three exports were linked to schools with fixed matching rules (src:ofSchool), and every class and
property whose comment starts with "Derived." has already been computed and can be queried like an asserted fact.
Load and query it with rdflib:
    from rdflib import Graph, Namespace
    g = Graph().parse("graph.ttl")
    EX, SRC = Namespace("http://example.org/br#"), Namespace("http://example.org/src#")
    rows = g.query("SELECT ...", initNs={{"ex": EX, "src": SRC}})
Schools are ex:sch-S<number> (e.g. ex:sch-S017) and every name an export gives a school is an ex:name literal;
buildings are ex:bldg-<code> (e.g. ex:bldg-X410). Records no school could be linked to are typed src:Unmatched.
{doc}

Ontology (Turtle):
{ttl}

Sample triples (the graph holds many more):
{sample}

""" + PROGRAM


# ---- prompt pieces -------------------------------------------------------------------------------------------------
def export(sl, name):
    return EXPORTS / sl / f"{name}.json"


def compact(path):
    return json.dumps(json.loads(path.read_text(encoding="utf-8")), separators=(",", ":"), ensure_ascii=False)


def b4_sample(sl, k=2):
    out = []
    for name in ("locations", "demographics", "capacity"):
        rows = json.loads(export(sl, name).read_text(encoding="utf-8"))
        out.append(f"{name}.json rows:\n" + "\n".join(json.dumps(r, ensure_ascii=False) for r in rows[:k]))
    return "\n".join(out)


def c4_sample(sl):
    """Every triple about the first school in the graph and its primary building."""
    from rdflib import Graph, URIRef
    g = Graph().parse(RDF_DIR / f"materialized_{sl}.ttl")
    s = URIRef("http://example.org/br#sch-S001")
    b = next(g.objects(s, URIRef("http://example.org/br#primaryBuilding")))
    lines = []
    for node in (s, b):
        for p, o in sorted(g.predicate_objects(node)):
            lines.append(f"{node.n3(g.namespace_manager)} {p.n3(g.namespace_manager)} {o.n3(g.namespace_manager)} .")
    return "\n".join(lines)


@functools.lru_cache(maxsize=None)
def system_prompt(cond, sl):
    """Built once per (condition, slice): identical for every question, so the prompt cache applies."""
    if cond == "M4":
        return M4_SYSTEM.format(spec=SPEC)
    if cond == "A4":
        return A4_SYSTEM.format(doc=common_doc(), loc=compact(export(sl, "locations")),
                                dem=compact(export(sl, "demographics")), cap=compact(export(sl, "capacity")),
                                spec=SPEC)
    prog = dict(spec=SPEC, timeout=sandbox.TIMEOUT_S)
    if cond == "B4":
        return B4_SYSTEM.format(doc=common_doc(), sample=b4_sample(sl), **prog)
    return C4_SYSTEM.format(doc=common_doc(), ttl=ONTOLOGY.read_text(encoding="utf-8"), sample=c4_sample(sl), **prog)


# ---- execution -----------------------------------------------------------------------------------------------------
def sandbox_files(cond, sl, code):
    """Every file the sandbox gets; no path under data/hidden/."""
    main = sandbox.PRELUDE + GUARD + PATH_FIX + code
    if cond == "B4":
        return {"locations.json": export(sl, "locations"), "demographics.json": export(sl, "demographics"),
                "capacity.json": export(sl, "capacity"), "glue4.py": GLUE, "match4.py": MATCH, "main.py": main}
    return {"graph.ttl": RDF_DIR / f"materialized_{sl}.ttl", "main.py": main}


def executor(cond):
    def execute(text, q):  # run_B.execute's logic with exp4 files
        blocks = run_B.CODE_RE.findall(text or "")
        if not blocks:
            return None, "no ```python code block found in your reply", {}
        r = sandbox._run(["main.py"], sandbox_files(cond, q["slice"], blocks[-1]))
        info = {k: r[k] for k in ("returncode", "timeout", "stdout", "stderr")}
        if r["timeout"]:
            return None, f"the program timed out after {sandbox.TIMEOUT_S} s", info
        if r["returncode"] != 0:
            return None, f"the program raised an error:\n{r['stderr'][-1500:]}", info
        final = parse_answer(r["stdout"])
        if final is None:
            return None, f"the program printed no answer JSON object. Output ended with:\n{r['stdout'][-800:]}", info
        return final, None, info
    return execute


def caveat_of(attempt):
    """The CAVEAT: lines of the final attempt (reply text and program output), or None."""
    lines = [ln.strip() for src in (attempt.get("text") or "", attempt.get("stdout") or "")
             for ln in src.splitlines() if CAVEAT_RE.match(ln)]
    return "\n".join(lines) or None


def run(cond, q, repeat=1):
    tag = f"e4-{cond}" + (f"-r{repeat}" if repeat > 1 else "")
    if cond in ("A4", "M4"):
        rec = llm.call(tag, system_prompt(cond, q["slice"]), [{"role": "user", "content": common.question_prompt(q)}],
                       cache_system=True)
        final = parse_answer(rec["text"])
        out = dict(condition=cond, qid=q["qid"], final=final, retries=0, timeouts=0,
                   error=None if final else "no parseable answer", attempts=[dict(text=rec["text"])],
                   **{k: rec[k] for k in ("tokens_in", "tokens_out", "latency_s", "cost_usd", "cached")})
    else:
        out = common.solve_with_retry(tag, system_prompt(cond, q["slice"]), q, executor(cond))
        out["condition"] = cond
    out["caveat"] = caveat_of(out["attempts"][-1])
    out["repeat"] = repeat
    out["prompt_version"] = PROMPT_VERSION.get(cond)   # records from before this field are version 1
    return out


# ---- questions, models, results ------------------------------------------------------------------------------------
def load_questions(slices, split):
    qs = json.loads((HERE / "data" / "questions.json").read_text(encoding="utf-8"))
    return [q for q in qs if q["slice"] in slices and q["split"] == split]


def use_model(model):
    """Point exp1's llm.call at the chosen model; returns the folder name for its results. A name without "/" must
    be exp1's model: llm.call is bound to it, so any other Anthropic name would silently run Haiku."""
    if "/" not in model and model != llm.MODEL:
        sys.exit(f"--model {model!r}: Anthropic runs use exp1's model {llm.MODEL!r}; hosted models need a '/'")
    if "/" in model:
        import openrouter_llm
        openrouter_llm.MODEL, openrouter_llm.CACHE = model, HERE / "cache"
        llm.call = openrouter_llm.call
        return openrouter_llm._safe(model)
    return model.replace(":", "_").replace("/", "_")


def results_path(model_dir, cond, repeat, split):
    return HERE / "results" / model_dir / f"{cond}_r{repeat}_{split}.jsonl"


def price(model):
    """($ per M input tokens, $ per M output tokens)."""
    if "/" in model:
        import openrouter_llm
        p_in, p_out, _ = openrouter_llm.model_info(model)
        return p_in, p_out
    return 1.0, 5.0  # Haiku 4.5


def dry_run(cond, qs, model, repeats):
    """Calls and a cost estimate, then the 1.6x correction used in every experiment. Haiku caches the system prompt
    (one cache write at 1.25x per slice and repeat, then reads at 0.1x, as exp1's estimator assumes); hosted models
    are priced with no caching, to stay conservative."""
    p_in, p_out = price(model)
    cached = "/" not in model
    calls = tokens_in = tokens_out = cost = 0.0
    for sl in sorted({q["slice"] for q in qs}):
        sub = [q for q in qs if q["slice"] == sl]
        system = llm.approx_tokens(system_prompt(cond, sl))
        single = cond in ("A4", "M4")
        per_q = 1.0 if single else 1.2
        n = len(sub) * per_q * repeats
        out_t = 500 if single else 800
        extra = 60 + (0 if single else 0.2 * out_t)                 # question, plus the retry's added turns
        sys_factor = ((1.25 + 0.1 * (n / repeats - 1)) * repeats / n) if cached and n else 1.0
        calls += n
        tokens_in += n * (system + extra)
        tokens_out += n * out_t
        cost += n * (system * sys_factor + extra) / 1e6 * p_in + n * out_t / 1e6 * p_out
        print(f"  {cond} {sl}: {len(sub)} questions x {repeats} repeat(s), system prompt ~{system:,.0f} tokens")
    print(f"  {cond} {model}: ~{calls:.0f} calls, ~{tokens_in / 1e6:.2f}M in / {tokens_out / 1e6:.2f}M out"
          f"{' (system prompt cached)' if cached else ''}, ${cost:.2f}, ${cost * 1.6:.2f} with the 1.6x correction")
    return cost


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("condition", choices=CONDITIONS)
    p.add_argument("--model", default=llm.MODEL)
    p.add_argument("--slice", default="all")
    p.add_argument("--split", default="dev", choices=["dev", "test"])
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--repeats", type=int, default=1, help="dry run only: repeats to price")
    p.add_argument("--limit", type=int, default=0, help="run at most this many questions (pipeline checks)")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    slices = SLICES if a.slice == "all" else (a.slice,)
    if a.condition == "A4":
        slices = tuple(s for s in slices if s in A4_SLICES)
    qs = load_questions(slices, a.split)
    if a.dry_run:
        dry_run(a.condition, qs, a.model, a.repeats)
        sys.exit(0)
    model_dir = use_model(a.model)
    if "/" in a.model:
        import openrouter_llm
        openrouter_llm.REPEAT = a.repeat
    path = results_path(model_dir, a.condition, a.repeat, a.split)
    path.parent.mkdir(parents=True, exist_ok=True)
    done = {json.loads(ln)["qid"] for ln in path.read_text(encoding="utf-8").splitlines() if ln} if path.exists() else set()
    todo = [q for q in qs if q["qid"] not in done][: a.limit or None]
    print(f"{a.condition} {a.model} repeat {a.repeat} {a.split}: {len(todo)} to run ({len(done)} already saved)")
    spent = 0.0
    for i, q in enumerate(todo, 1):
        rec = run(a.condition, q, a.repeat)
        rec["model"] = a.model
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        spent += 0 if rec["cached"] else rec["cost_usd"]
        print(f"  [{i}/{len(todo)}] {q['qid']} {rec['latency_s']:.0f}s" + (f" error: {rec['error'][:80]}" if rec["error"] else ""))
    print(f"wrote {path} | spent ${spent:.4f}")
