"""questions4.py - generate Experiment 4's questions (data/questions.json) and answers (data/hidden/answers.json).

Questions refer to buildings by code (visible in both Locations and Capacity) and to schools by the name one source
gives them, so most need the sources linked by name. Kinds:

  cross (need two sources linked by school name)
    displaced_band      If building B closes, how many students in a grade band attend the displaced schools?
                        (Capacity decides displacement, Demographics the grade counts)
    displaced_ell       ... how many English language learners attend the displaced schools?
    displaced_category  ... which displaced schools have a given category in the Locations list?
    still_housed        If the primary building of a Locations-named school closes, does it still have students in
                        another building? (Locations primary building, Capacity buildings)
    cohabitants         Which other schools have students in a building where a Demographics-named school has
                        students? (Demographics name -> Capacity)
  control (one source)
    bldg_students       How many students are enrolled in building B? (Capacity)
    primary_count       How many schools list building B as their primary building? (Locations)

Only buildings and schools whose truth is fully covered by the hidden key are used: no unlinked school row in the
building, a demographic row for every school a Demographics count needs, unambiguous names. The DEV/TEST split is drawn
once, here, with a fixed seed, and never moves.

Run (from the repo root): python exp4/questions4.py
"""
import json
import random
from pathlib import Path

import truth4 as T

HERE = Path(__file__).resolve().parent
SEED = 4
PLAN = {  # kind: (TEST, DEV) per slice
    "displaced_band": (3, 2), "displaced_ell": (3, 2), "displaced_category": (3, 2), "still_housed": (3, 2),
    "cohabitants": (3, 2), "bldg_students": (1, 1), "primary_count": (2, 1)}
BAND_TEXT = {"elementary": "kindergarten to grade 5", "middle": "grades 6 to 8", "high": "grades 9 to 12"}
CROSS = {"displaced_band", "displaced_ell", "displaced_category", "still_housed", "cohabitants"}
EXPOSED_PLAN = {"D10": (1, 0), "BX": (3, 1)}  # exposed stratum, per cross kind: (TEST, DEV)
ANSWER_TYPE = {"displaced_band": "number", "displaced_ell": "number", "displaced_category": "set",
               "still_housed": "bool", "cohabitants": "set", "bldg_students": "number", "primary_count": "number"}


def unambiguous(sl, name):
    return bool(name) and not T.canonicalizer(sl).get(name.strip().lower(), "").startswith("ambiguous")


def clean_buildings(sl):
    """Buildings where every school row is linked and every affected school has a demographic row."""
    k = T.key(sl)
    loc = json.loads((HERE / "data" / "exports" / sl / "locations.json").read_text(encoding="utf-8"))
    unlinked = {loc[i]["primary_building_code"] for i in k["unmatched_rows"]["locations"]}
    out = []
    for b in k["buildings"]:
        aff = T.affected(sl, b)
        if b in unlinked or len(aff) < 2:
            continue
        if all(T.schools(sl)[d].get("demo") for d in aff):
            out.append(b)
    return out


def candidates(sl, rng, buildings=None, school_ok=None):
    """Every possible (kind, params, text, answer) for one slice. By default the clean stratum: clean buildings and
    every school; the exposed stratum passes its own buildings and school filter."""
    S = T.schools(sl)
    cands = {k: [] for k in PLAN}
    clean = set(clean_buildings(sl)) if buildings is None else set(buildings)
    school_ok = school_ok or (lambda d: True)
    for b in (clean_buildings(sl) if buildings is None else buildings):
        disp = T.displaced(sl, b)
        if disp:
            for band, fields in T.BANDS.items():
                counts = [T.demo_count(sl, d, fields) for d in disp]
                n = None if None in counts else sum(counts)
                if n:
                    cands["displaced_band"].append(dict(
                        params={"building": b, "band": band}, answer=n,
                        text=f"If building {b} closes, how many students in {BAND_TEXT[band]} attend the schools that "
                             f"have no other building where they have students?"))
            ell = [T.demo_count(sl, d, ["english_language_learners"]) for d in disp]
            if None not in ell:
                cands["displaced_ell"].append(dict(
                    params={"building": b}, answer=sum(ell),
                    text=f"If building {b} closes, how many English language learners attend the schools that have "
                         f"no other building where they have students?"))
            cats = sorted({S[d]["category"] for d in disp if S[d]["category"]})
            for c in cats:
                ans = sorted(d for d in disp if S[d]["category"] == c)
                if all(S[d]["loc_rows"] for d in disp):
                    cands["displaced_category"].append(dict(
                        params={"building": b, "category": c}, answer=ans,
                        text=f"If building {b} closes, which of the schools that have no other building where they "
                             f"have students are classified as \"{c}\" in the school locations list? Name the schools."))
        cands["bldg_students"].append(dict(
            params={"building": b}, answer=T.key(sl)["buildings"][b]["enroll"],
            text=f"How many students are enrolled in building {b}?"))
        prim = sorted({d for d, e in S.items() if e["primary_building"] == b and e["loc_rows"]})
        if prim:
            cands["primary_count"].append(dict(
                params={"building": b}, answer=len(prim),
                text=f"How many schools in the school locations list have building {b} as their primary building?"))
    for d, e in S.items():
        if not school_ok(d):
            continue
        if e["loc_rows"] and e["cap_rows"] and e["primary_building"] in clean and len(e["loc_names"]) == 1 \
                and unambiguous(sl, e["loc_names"][0]):
            others = [b for b in T.buildings_of(sl, d) if b != e["primary_building"]]
            cands["still_housed"].append(dict(
                params={"school": d}, answer=bool(others),
                text=f"If the primary building of \"{e['loc_names'][0]}\" (as named in the school locations list) "
                     f"closes, does that school still have students in another building?"))
        if e.get("demo") and e["cap_rows"] and unambiguous(sl, e["demo_name"]) \
                and all(b in clean for b in T.buildings_of(sl, d)):
            co = sorted({x for b in T.buildings_of(sl, d) for x in T.affected(sl, b)} - {d})
            if co:
                cands["cohabitants"].append(dict(
                    params={"school": d}, answer=co,
                    text=f"Which other schools have students in a building where \"{e['demo_name']}\" (as named in "
                         f"the demographic snapshot) has students? Name the schools."))
    return cands


def missed_schools(sl):
    """Schools whose links the shared matcher (match4) gets wrong or misses, judged against the hidden key, plus
    schools with no Locations row (the matcher cannot reach them)."""
    import match4
    key = T.schools(sl)
    loc2dbn = {i: d for d, e in key.items() for i in e["loc_rows"]}
    bad = {d for d, e in key.items() if not e["loc_rows"]}
    for s in match4.resolve(sl)["schools"]:
        d = loc2dbn.get(s["loc_rows"][0])
        if d and ((s["demo_row"] is None) != (key[d].get("demo_row") is None)
                  or set(s["cap_rows"]) != {r["row"] for r in key[d]["cap_rows"]}):
            bad.add(d)
    return bad


def exposed_candidates(sl, rng):
    """The exposed stratum: buildings and schools that involve at least one missed school (chosen by involvement,
    before knowing whether the answer changes)."""
    bad = missed_schools(sl)
    k = T.key(sl)
    loc = json.loads((HERE / "data" / "exports" / sl / "locations.json").read_text(encoding="utf-8"))
    unlinked = {loc[i]["primary_building_code"] for i in k["unmatched_rows"]["locations"]}
    blds = [b for b in k["buildings"] if b not in unlinked and len(T.affected(sl, b)) >= 2
            and set(T.affected(sl, b)) & bad]
    involved = lambda d: d in bad or any(set(T.affected(sl, b)) & bad for b in T.buildings_of(sl, d))
    cands = candidates(sl, rng, buildings=blds, school_ok=involved)
    for kind in ("displaced_band", "displaced_ell", "displaced_category"):  # the displaced set itself must be involved
        cands[kind] = [c for c in cands[kind] if set(T.displaced(sl, c["params"]["building"])) & bad
                       or set(T.affected(sl, c["params"]["building"])) & bad]
    return {kd: v for kd, v in cands.items() if kd in CROSS}


H3_PLAN = {"charter_affected": (2, 1), "largest_displaced": (2, 1), "serves_grade12": (2, 1),
           "primary_elsewhere": (2, 1)}  # per slice: (TEST, DEV)
H3_TYPE = {"charter_affected": "number", "largest_displaced": "set", "serves_grade12": "set",
           "primary_elsewhere": "number"}


def h3_candidates(sl):
    """The H3 stratum: questions needing logic neither B4's glue nor C4's rules compute, composed from pieces both
    expose (definitions, raw fields). Only clean buildings with no missed school, so H3 measures composition, not
    resolution."""
    S = T.schools(sl)
    bad = missed_schools(sl)
    loc = json.loads((HERE / "data" / "exports" / sl / "locations.json").read_text(encoding="utf-8"))
    field = lambda d, f: loc[S[d]["loc_rows"][0]][f]
    cands = {k: [] for k in H3_PLAN}
    for b in clean_buildings(sl):
        aff, disp = T.affected(sl, b), T.displaced(sl, b)
        if set(aff) & bad or not all(S[d]["loc_rows"] for d in aff):
            continue
        cands["charter_affected"].append(dict(
            params={"building": b}, answer=sum(field(d, "managed_by_name") == "Charter" for d in aff),
            text=f"If building {b} closes, how many of the schools with students in it are charter schools according "
                 f"to the school locations list?"))
        enrol = sorted(((T.enrolment(sl, d), d) for d in disp), reverse=True)
        if len(enrol) >= 2 and enrol[0][0] > enrol[1][0]:
            cands["largest_displaced"].append(dict(
                params={"building": b}, answer=[enrol[0][1]],
                text=f"If building {b} closes, which of the schools that have no other building where they have "
                     f"students has the highest enrolment? Name the school."))
        g12 = sorted(d for d in aff if "12" in field(d, "grades_final_text").split(","))
        cands["serves_grade12"].append(dict(
            params={"building": b}, answer=g12,
            text=f"If building {b} closes, which of the schools with students in it serve grade 12 according to the "
                 f"grades in the school locations list? Name the schools."))
        cands["primary_elsewhere"].append(dict(
            params={"building": b}, answer=sum(S[d]["primary_building"] != b for d in aff),
            text=f"How many of the schools with students in building {b} have a different primary building in the "
                 f"school locations list?"))
    return cands


def pick(cands, kind, n, rng):
    pool = list(cands[kind])
    if kind == "still_housed":  # balance yes and no where possible
        yes = [c for c in pool if c["answer"]]
        no = [c for c in pool if not c["answer"]]
        rng.shuffle(yes), rng.shuffle(no)
        out = []
        while len(out) < n and (yes or no):
            src = yes if (len(out) % 2 == 0 and yes) or not no else no
            out.append(src.pop())
        return out
    rng.shuffle(pool)
    seen, out = set(), []
    for c in pool:  # one question per building per kind
        b = c["params"].get("building", c["params"].get("school"))
        if b not in seen:
            seen.add(b), out.append(c)
        if len(out) == n:
            break
    return out


def main():
    rng = random.Random(SEED)
    questions, answers = [], {}
    for sl in T.SLICES:
        cands = candidates(sl, rng)
        i = 0
        for kind, (n_test, n_dev) in PLAN.items():
            chosen = pick(cands, kind, n_test + n_dev, rng)
            if len(chosen) < n_test + n_dev:
                print(f"  {sl} {kind}: only {len(chosen)} of {n_test + n_dev} available")
            splits = ["test"] * n_test + ["dev"] * n_dev
            rng.shuffle(splits)
            for c, split in zip(chosen, splits):
                qid = f"e4-{sl}-{i:02d}"
                i += 1
                questions.append({"qid": qid, "slice": sl, "kind": kind, "scope": "cross" if kind in CROSS else "control",
                                  "stratum": "clean", "answer_type": ANSWER_TYPE[kind], "split": split,
                                  "text": c["text"]})
                answers[qid] = {"answer": c["answer"], "params": c["params"]}
    # exposed stratum (H2): its own seed, drawn after the clean stratum so the clean questions do not change
    rng_x = random.Random(SEED + 1000)
    seen = {q["text"] for q in questions}
    for sl, (n_test, n_dev) in EXPOSED_PLAN.items():
        cands = exposed_candidates(sl, rng_x)
        i = 0
        for kind in sorted(CROSS):
            pool = {kd: [c for c in v if c["text"] not in seen] for kd, v in cands.items()}
            chosen = pick(pool, kind, n_test + n_dev, rng_x)
            if len(chosen) < n_test + n_dev:
                print(f"  exposed {sl} {kind}: only {len(chosen)} of {n_test + n_dev} available")
            splits = ["test"] * n_test + ["dev"] * n_dev
            rng_x.shuffle(splits)
            for c, split in zip(chosen, splits):
                qid = f"e4-{sl}-x{i:02d}"
                i += 1
                seen.add(c["text"])
                questions.append({"qid": qid, "slice": sl, "kind": kind, "scope": "cross", "stratum": "exposed",
                                  "answer_type": ANSWER_TYPE[kind], "split": split, "text": c["text"]})
                answers[qid] = {"answer": c["answer"], "params": c["params"]}
    # H3 stratum (exploratory): its own seed, drawn after the clean and exposed strata so they do not change
    rng_h = random.Random(SEED + 2000)
    for sl in T.SLICES:
        cands = h3_candidates(sl)
        i = 0
        for kind, (n_test, n_dev) in H3_PLAN.items():
            pool = [c for c in cands[kind] if c["text"] not in seen]
            rng_h.shuffle(pool)
            pool.sort(key=lambda c: not c["answer"])  # non-zero / non-empty answers first; zeros only to fill
            chosen, used = [], set()
            for c in pool:  # one question per building per kind, in that order
                if c["params"]["building"] not in used and len(chosen) < n_test + n_dev:
                    used.add(c["params"]["building"]), chosen.append(c)
            if len(chosen) < n_test + n_dev:
                print(f"  h3 {sl} {kind}: only {len(chosen)} of {n_test + n_dev} available")
            splits = ["test"] * n_test + ["dev"] * n_dev
            rng_h.shuffle(splits)
            for c, split in zip(chosen, splits):
                qid = f"e4-{sl}-h{i:02d}"
                i += 1
                seen.add(c["text"])
                questions.append({"qid": qid, "slice": sl, "kind": kind, "scope": "cross", "stratum": "h3",
                                  "answer_type": H3_TYPE[kind], "split": split, "text": c["text"]})
                answers[qid] = {"answer": c["answer"], "params": c["params"]}
    # for every question, record whether it involves a school the shared matcher misses (analysis of H2)
    bad = {sl: missed_schools(sl) for sl in T.SLICES}
    for q in questions:
        p, sl = answers[q["qid"]]["params"], q["slice"]
        inv = set(T.affected(sl, p["building"])) if "building" in p else \
            {p["school"]} | {x for b in T.buildings_of(sl, p["school"]) for x in T.affected(sl, b)}
        answers[q["qid"]]["involves_missed"] = sorted(inv & bad[sl])
    (HERE / "data" / "questions.json").write_text(json.dumps(questions, indent=1, ensure_ascii=False) + "\n",
                                                  encoding="utf-8", newline="\n")
    (T.HIDDEN / "answers.json").write_text(json.dumps(answers, indent=1, ensure_ascii=False) + "\n",
                                           encoding="utf-8", newline="\n")
    from collections import Counter
    print(Counter((q["stratum"], q["slice"], q["split"]) for q in questions))
    print("involving a missed school:", Counter((q["stratum"], q["split"], bool(answers[q["qid"]]["involves_missed"]))
                                               for q in questions))


if __name__ == "__main__":
    main()
