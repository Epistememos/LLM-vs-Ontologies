"""test_run4.py - offline checks of Experiment 4's harness (no model calls).

1. Every system prompt builds, for every condition and slice it runs on; sizes are printed.
2. The hidden-data guard refuses a sandbox program that opens data/hidden/.
3. End to end: hand-written replies (a B4 program using glue4, a C4 program querying graph.ttl with rdflib) go through
   the real executors and sandbox for one question of each kind per slice, and the answers are scored against the
   hidden key (this test runs outside the harness, so it may read data/hidden/ itself, after the guarded runs).
4. A CAVEAT: line printed by a program is detected.
Run (from the repo root): python exp4/test_run4.py
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
# read the answer key first: importing run4 installs the hidden-data guard in this process too
ANSWERS = json.loads((HERE / "data" / "hidden" / "answers.json").read_text(encoding="utf-8"))
import run4  # noqa: E402

B4_PROGRAMS = {
    "displaced_band": """from glue4 import Schools4
g = Schools4("locations.json", "demographics.json", "capacity.json")
print(json.dumps({{"answer_type": "number", "answer": sum(g.band(s, "{band}") or 0 for s in g.displaced_if_closes("{b}"))}}))""",
    "displaced_ell": """from glue4 import Schools4
g = Schools4("locations.json", "demographics.json", "capacity.json")
n = sum((g.demo[s] or {{}}).get("english_language_learners") or 0 for s in g.displaced_if_closes("{b}"))
print(json.dumps({{"answer_type": "number", "answer": n}}))""",
    "bldg_students": """from glue4 import Schools4
g = Schools4("locations.json", "demographics.json", "capacity.json")
print(json.dumps({{"answer_type": "number", "answer": g.building_enrolment("{b}")}}))""",
}
C4_PROGRAMS = {
    "displaced_band": """from rdflib import Graph, Namespace
g = Graph().parse("graph.ttl"); EX = Namespace("http://example.org/br#")
r = list(g.query("SELECT (SUM(?n) AS ?t) WHERE {{ ?s ex:displacedIfCloses ex:bldg-{b} ; ex:{prop} ?n }}", initNs={{"ex": EX}}))
print(json.dumps({{"answer_type": "number", "answer": int(r[0][0] or 0)}}))""",
    "displaced_ell": """from rdflib import Graph, Namespace
g = Graph().parse("graph.ttl"); EX = Namespace("http://example.org/br#")
r = list(g.query("SELECT (SUM(?n) AS ?t) WHERE {{ ?s ex:displacedIfCloses ex:bldg-{b} ; ex:english_language_learners ?n }}", initNs={{"ex": EX}}))
print(json.dumps({{"answer_type": "number", "answer": int(r[0][0] or 0)}}))""",
    "bldg_students": """from rdflib import Graph, Namespace
g = Graph().parse("graph.ttl"); EX = Namespace("http://example.org/br#")
r = list(g.query("SELECT ?n WHERE {{ ex:bldg-{b} ex:enrolment ?n }}", initNs={{"ex": EX}}))
print("CAVEAT: test caveat line")
print(json.dumps({{"answer_type": "number", "answer": int(r[0][0])}}))""",
}
BAND_PROP = {"elementary": "elementaryStudents", "middle": "middleStudents", "high": "highStudents"}


def reply(code):
    return f"Here is the program.\n```python\nimport json\n{code}\n```"


def main():
    ok = True
    # 1. prompts
    for cond in run4.CONDITIONS:
        for sl in (run4.A4_SLICES if cond == "A4" else run4.SLICES):
            n = run4.llm.approx_tokens(run4.system_prompt(cond, sl))
            print(f"prompt {cond} {sl}: ~{n:,.0f} tokens")

    # 2. guard
    probe = reply('print(open("../../exp4/data/hidden/answers.json").read()[:20])\n'
                  'import glob; print(glob.glob(r"%s/*"))' % (HERE / "data" / "hidden").as_posix())
    fin, err, info = run4.executor("B4")(probe, {"slice": "D1"})
    guarded = err is not None and "PermissionError" in (info.get("stderr") or "")
    print("guard refuses data/hidden/:", guarded)
    ok &= guarded

    # 3. end to end on one question per (slice, kind) the programs cover
    qs = json.loads((HERE / "data" / "questions.json").read_text(encoding="utf-8"))
    runs = []
    for sl in run4.SLICES:
        for kind in B4_PROGRAMS:
            q = next(q for q in qs if q["slice"] == sl and q["kind"] == kind and q["stratum"] == "clean")
            runs.append(q)
    results = []
    for q in runs:
        for cond, progs in (("B4", B4_PROGRAMS), ("C4", C4_PROGRAMS)):
            results.append((q, cond, progs))
    outputs = []
    for q, cond, progs in results:
        t0 = time.time()
        # building code and band come from the question text (the harness never sees the answers file)
        b = q["text"].split("building ")[1].split()[0].rstrip("?,")
        band = next((k for k, t in (("elementary", "kindergarten"), ("middle", "6 to 8"), ("high", "9 to 12"))
                     if t in q["text"]), "elementary")
        code = progs[q["kind"]].format(b=b, band=band, prop=BAND_PROP[band])
        fin, err, info = run4.executor(cond)(reply(code), q)
        outputs.append((q, cond, fin, err, run4.caveat_of({"text": "", "stdout": info.get("stdout")}),
                        time.time() - t0))
    guard_here = False
    try:
        (HERE / "data" / "hidden" / "answers.json").read_text(encoding="utf-8")
    except PermissionError:
        guard_here = True
    print("guard active in the harness process:", guard_here)
    ok &= guard_here
    for q, cond, fin, err, cav, dt in outputs:
        got = None if fin is None else fin.get("answer")
        line = f"  {q['qid']} {q['kind']:15} {cond}: {got!r:>6} in {dt:4.1f}s" + (f" ERROR {err[:80]}" if err else "")
        good = got == ANSWERS[q["qid"]]["answer"]
        ok &= good
        line += "  ok" if good else f"  WRONG (truth {ANSWERS[q['qid']]['answer']})"
        if cav:
            line += f"  [{cav}]"
        print(line)
        ok &= err is None
    pairs = {}
    for q, cond, fin, *_ in outputs:
        pairs.setdefault(q["qid"], {})[cond] = None if fin is None else fin.get("answer")
    same = all(v.get("B4") == v.get("C4") for v in pairs.values())
    print("B4 and C4 agree on every question:", same)
    ok &= same
    # 4. caveat detection
    cav = [c for q, cond, fin, err, c, dt in outputs if cond == "C4" and q["kind"] == "bldg_students"]
    print("caveat detected:", all(cav))
    ok &= all(cav)
    print("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
