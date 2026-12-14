"""verify4.py - check that B4's glue and C4's rules give the same answer to every question, and where both differ from
the ground truth. Offline only: reads data/hidden/ for the questions' parameters and the truth.

The two setups share the matching rules, so they should agree everywhere; they should differ from the truth only on
questions involving a school the rules miss (the exposed stratum, and the few clean questions that involve one).
Run (from the repo root): python exp4/verify4.py
"""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import truth4 as T  # noqa: E402
from glue4 import Schools4  # noqa: E402
from rules4 import NS, load_materialized  # noqa: E402

BAND = {"elementary": "elementaryStudents", "middle": "middleStudents", "high": "highStudents"}


def glue_answer(g, q, p, sl):
    k = q["kind"]
    if k in ("displaced_band", "displaced_ell", "displaced_category"):
        disp = g.displaced_if_closes(p["building"])
        if k == "displaced_band":
            return sum(g.band(s, p["band"]) or 0 for s in disp)
        if k == "displaced_ell":
            return sum((g.demo[s] or {}).get("english_language_learners") or 0 for s in disp)
        return {g.name[s] for s in disp if g.category[s] == p["category"]}
    if k == "still_housed":
        s = g.resolve(T.schools(sl)[p["school"]]["loc_names"][0])
        return any(b != g.primary_building[s] for b in g.buildings_of(s))
    if k == "cohabitants":
        s = g.resolve(T.schools(sl)[p["school"]]["demo_name"])
        return {g.name[x] for b in g.buildings_of(s) for x in g.schools_in(b)} - {g.name[s]}
    if k == "bldg_students":
        return g.building_enrolment(p["building"])
    if k == "primary_count":
        return len(g.schools_with_primary_building(p["building"]))
    # H3: composed from what the glue exposes (definitions + raw rows)
    b = p.get("building")
    if k == "charter_affected":
        return sum(g.records(s)["locations"][0]["managed_by_name"] == "Charter" for s in g.schools_in(b))
    if k == "largest_displaced":
        return {g.name[max(g.displaced_if_closes(b), key=g.enrolment)]}
    if k == "serves_grade12":
        return {g.name[s] for s in g.schools_in(b)
                if "12" in g.records(s)["locations"][0]["grades_final_text"].split(",")}
    if k == "primary_elsewhere":
        return sum(g.primary_building[s] != b for s in g.schools_in(b))


def sparql_answer(graph, q, p, sl):
    k, b = q["kind"], f"<http://example.org/br#bldg-{p.get('building')}>"
    one = lambda query: [r[0] for r in graph.query(query, initNs=NS)]
    if k == "displaced_band":
        return int(one(f"SELECT (SUM(?n) AS ?t) WHERE {{ ?s ex:displacedIfCloses {b} ; ex:{BAND[p['band']]} ?n }}")[0] or 0)
    if k == "displaced_ell":
        return int(one(f"SELECT (SUM(?n) AS ?t) WHERE {{ ?s ex:displacedIfCloses {b} ; "
                       f"ex:english_language_learners ?n }}")[0] or 0)
    if k == "displaced_category":
        return {str(x) for x in one(f'SELECT ?n WHERE {{ ?s ex:displacedIfCloses {b} ; ex:category "{p["category"]}" ; '
                                    f'ex:locationName ?n }}')}
    if k == "still_housed":
        name = T.schools(sl)[p["school"]]["loc_names"][0].replace('"', '\\"')
        return bool(graph.query(f'ASK {{ ?s ex:locationName "{name}" ; ex:primaryBuilding ?p ; ex:hasStudentsIn ?o . '
                                f'FILTER(?o != ?p) }}', initNs=NS).askAnswer)
    if k == "cohabitants":
        name = T.schools(sl)[p["school"]]["demo_name"].replace('"', '\\"')
        return {str(x) for x in one(f'SELECT DISTINCT ?n WHERE {{ ?s ex:name "{name}" ; ex:hasStudentsIn ?b . '
                                    f'?o ex:hasStudentsIn ?b ; ex:locationName ?n . FILTER(?o != ?s) }}')}
    if k == "bldg_students":
        return int(one(f"SELECT ?n WHERE {{ {b} ex:enrolment ?n }}")[0])
    if k == "primary_count":
        return int(one(f"SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE {{ ?s ex:primaryBuilding {b} }}")[0])
    # H3: composed from the graph (derived facts + the raw src: records linked by src:ofSchool)
    if k == "charter_affected":
        return int(one(f'SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE {{ ?s ex:affectedIfCloses {b} . '
                       f'?r src:ofSchool ?s ; src:managed_by_name "Charter" }}')[0])
    if k == "largest_displaced":
        return {str(one(f"SELECT ?n WHERE {{ ?s ex:displacedIfCloses {b} ; ex:enrolment ?e ; ex:locationName ?n }} "
                        f"ORDER BY DESC(?e) LIMIT 1")[0])}
    if k == "serves_grade12":
        return {str(x) for x in one(f'SELECT DISTINCT ?n WHERE {{ ?s ex:affectedIfCloses {b} ; ex:locationName ?n . '
                                    f'?r a src:LocationRecord ; src:ofSchool ?s ; src:grades_final_text ?g . '
                                    f'FILTER(CONTAINS(CONCAT(",", ?g, ","), ",12,")) }}')}
    if k == "primary_elsewhere":
        return int(one(f"SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE {{ ?s ex:affectedIfCloses {b} ; ex:primaryBuilding ?p . "
                       f"FILTER(?p != {b}) }}")[0])


def canon(sl, ans):
    """Sets of names -> sets of DBNs (via the hidden key); other answers unchanged."""
    if isinstance(ans, set):
        c = T.canonicalizer(sl)
        return sorted(c.get(n.strip().lower(), "unknown:" + n) for n in ans)
    return ans


def main():
    qs = json.loads((HERE / "data" / "questions.json").read_text(encoding="utf-8"))
    A = json.loads((T.HIDDEN / "answers.json").read_text(encoding="utf-8"))
    tally, issues = Counter(), []
    for sl in T.SLICES:
        d = HERE / "data" / "exports" / sl
        g = Schools4(d / "locations.json", d / "demographics.json", d / "capacity.json")
        graph, _ = load_materialized(sl)
        for q in (q for q in qs if q["slice"] == sl):
            p, truth = A[q["qid"]]["params"], A[q["qid"]]["answer"]
            ga, sa = canon(sl, glue_answer(g, q, p, sl)), canon(sl, sparql_answer(graph, q, p, sl))
            truth = sorted(truth) if isinstance(truth, list) else truth
            exposed = bool(A[q["qid"]]["involves_missed"])
            tally[(q["stratum"], "glue == rules", ga == sa)] += 1
            tally[(q["stratum"], "glue == truth", ga == truth)] += 1
            if ga != sa or (ga != truth and not exposed):
                issues.append((q["qid"], q["kind"], "glue", ga, "rules", sa, "truth", truth))
    for k in sorted(tally):
        print(k, tally[k])
    print(f"unexpected: {len(issues)} (glue and rules disagree, or differ from truth without a matcher miss)")
    for i in issues[:10]:
        print("  ", i)


if __name__ == "__main__":
    main()
