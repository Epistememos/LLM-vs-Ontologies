"""key4.py - build Experiment 4's exports (what the conditions see) and its hidden key (what only the scorer sees).

Reads the frozen snapshot (data/raw/, data/hidden/crosswalk.json) and writes, for each slice:
  data/exports/<slice>/locations.json      School Locations 2018-19 rows, city IDs removed
  data/exports/<slice>/demographics.json   Demographic Snapshot 2018-19 rows, DBN removed
  data/exports/<slice>/capacity.json       Capacity and Utilization rows (one per school x building), org ID removed
  data/hidden/key_<slice>.json             every school's DBN, its rows and names in each source, its buildings

Slices are geographical districts of the 2018-19 Locations list: D1 (Manhattan District 1), D10 (Bronx District 10),
BX (Bronx Districts 7-12). A source row belongs to a slice when it describes a slice school (through the crosswalk) or,
for rows with no counterpart, when it sits in the slice by its own geography (Capacity: a slice building; Demographics:
a DBN whose district prefix is a slice district). Those unmatched rows are kept: they are part of the real mess.

Linking (hidden, exact): Locations -> DBN through the state BEDS code; Capacity -> DBN through the org ID (= location
code); Demographics carries the DBN. The crosswalk is the 2019-20 Locations list, which has all three codes.

Run (from the repo root): python exp4/key4.py
"""
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW, HIDDEN, EXPORTS = HERE / "data" / "raw", HERE / "data" / "hidden", HERE / "data" / "exports"
SLICES = {"D1": {"1"}, "D10": {"10"}, "BX": {str(d) for d in range(7, 13)}}

LOC_FIELDS = ["location_name", "primary_address_line_1", "primary_building_code", "geographical_district_code",
              "location_category_description", "grades_final_text", "managed_by_name"]
DEMO_FIELDS = ["school_name", "total_enrollment", "grade_3k", "grade_pk_half_day_full_day", "grade_k"] + \
              [f"grade_{g}" for g in range(1, 13)] + \
              ["female", "male", "asian", "black", "hispanic", "multi_racial", "native_american", "white",
               "missing_race_ethnicity_data", "students_with_disabilities", "english_language_learners", "poverty",
               "economic_need_index"]
CAP_FIELDS = ["bldg_id", "bldg_name", "organization_name", "org_enroll", "org_target_cap", "org_target_util",
              "bldg_enroll", "target_bldg_cap", "target_bldg_util"]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def s(x):
    return (x or "").strip()


def num(x):
    return None if x in (None, "") else int(float(x))


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def main():
    loc, dem, cap = (load(RAW / f"{n}.json") for n in ("locations", "demographics", "capacity"))
    xw = load(HIDDEN / "crosswalk.json")
    beds2dbn = {s(r.get("beds")): s(r["system_code"]) for r in xw if s(r.get("beds"))}
    lc2dbn = {s(r["location_code"]): s(r["system_code"]) for r in xw}

    for name, districts in SLICES.items():
        L = [r for r in loc if s(r["geographical_district_code"]) in districts]
        slice_dbns = {beds2dbn[s(r["beds_number"])] for r in L if s(r["beds_number"]) in beds2dbn}
        slice_lcs = {s(r["location_code"]) for r in L}
        buildings = {s(r["primary_building_code"]) for r in L}
        C = [r for r in cap if s(r["org_id"]) in slice_lcs or lc2dbn.get(s(r["org_id"])) in slice_dbns
             or s(r["bldg_id"]) in buildings]
        prefixes = {d.zfill(2) for d in districts}
        D = [r for r in dem if s(r["dbn"]) in slice_dbns or s(r["dbn"])[:2] in prefixes]

        # exports: hidden IDs removed, rows in a fixed order that does not follow the IDs. Each exported row is kept
        # paired with its source row, so the key is built from the source IDs, never by matching values.
        pl = sorted((({f: s(r.get(f)) for f in LOC_FIELDS}, r) for r in L),
                    key=lambda p: (p[0]["location_name"].lower(), p[0]["primary_building_code"], s(p[1]["beds_number"])))
        pd_ = sorted((({f: s(r.get(f)) for f in DEMO_FIELDS}, r) for r in D),
                     key=lambda p: (p[0]["school_name"].lower(), s(p[1]["dbn"])))
        pc = sorted((({f: s(r.get(f)) for f in CAP_FIELDS}, r) for r in C),
                    key=lambda p: (p[0]["bldg_id"], p[0]["organization_name"].lower(), s(p[1]["org_id"])))
        exp_loc, exp_dem, exp_cap = ([p[0] for p in ps] for ps in (pl, pd_, pc))
        for fname, rows in (("locations", exp_loc), ("demographics", exp_dem), ("capacity", exp_cap)):
            write(EXPORTS / name / f"{fname}.json", rows)

        # hidden key: one entry per canonical school (DBN), plus each unmatched row
        schools = defaultdict(lambda: {"loc_names": [], "loc_rows": [], "demo_name": None, "cap_name": None,
                                       "category": None, "primary_building": None, "cap_rows": []})
        unmatched = {"locations": [], "demographics": [], "capacity": []}
        for i, (r, src) in enumerate(pl):
            dbn = beds2dbn.get(s(src["beds_number"]))
            if not dbn:
                unmatched["locations"].append(i)
                continue
            e = schools[dbn]
            e["loc_rows"].append(i)
            if r["location_name"] not in e["loc_names"]:
                e["loc_names"].append(r["location_name"])
            e["category"] = r["location_category_description"]
            e["primary_building"] = r["primary_building_code"]
        for i, (r, src) in enumerate(pd_):
            dbn = s(src["dbn"])
            if dbn:
                e = schools[dbn]
                e["demo_row"], e["demo_name"] = i, r["school_name"]
                e["demo"] = {f: num(r[f]) if f not in ("school_name", "poverty", "economic_need_index") else r[f]
                             for f in DEMO_FIELDS}
            else:
                unmatched["demographics"].append(i)
        for i, (r, src) in enumerate(pc):
            dbn = lc2dbn.get(s(src["org_id"]))
            if dbn:
                e = schools[dbn]
                e["cap_name"] = r["organization_name"]
                e["cap_rows"].append({"row": i, "bldg_id": r["bldg_id"], "org_enroll": num(r["org_enroll"]),
                                      "org_target_cap": num(r["org_target_cap"])})
            else:
                unmatched["capacity"].append(i)
        bldg = {}
        for r in exp_cap:  # a building's rows repeat its figures; some rows (e.g. pre-K centres) leave them empty
            b = bldg.setdefault(r["bldg_id"], {"name": r["bldg_name"], "enroll": None, "target_cap": None})
            for k, field in (("enroll", "bldg_enroll"), ("target_cap", "target_bldg_cap")):
                if b[k] is None:
                    b[k] = num(r[field])
        key = {"slice": name, "districts": sorted(districts, key=int), "schools": dict(sorted(schools.items())),
               "buildings": dict(sorted(bldg.items())), "unmatched_rows": unmatched}
        write(HIDDEN / f"key_{name}.json", key)
        cover = defaultdict(int)
        for e in schools.values():
            cover["L" * bool(e["loc_rows"]) + "D" * (e["demo_name"] is not None) + "C" * bool(e["cap_rows"])] += 1
        print(f"{name:4} exports: locations {len(exp_loc)}, demographics {len(exp_dem)}, capacity {len(exp_cap)} | "
              f"key: {len(schools)} schools by source coverage {dict(sorted(cover.items()))}, {len(bldg)} buildings | "
              "unlinked rows: " + ", ".join(f"{k} {len(v)}" for k, v in unmatched.items()))


if __name__ == "__main__":
    main()
