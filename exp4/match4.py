"""match4.py - the entity-resolution rules shared by Experiment 4's B4 (Python glue) and C4 (ontology) conditions.

Reads only the exports (data/exports/<slice>/), never data/hidden/. It decides which rows in the three sources describe
the same school, using what the rows themselves carry, and returns one record per resolved school. Both B4 and C4 are
built from this output, so they inherit exactly the same matches and the same mistakes.

Rules, applied per slice:
  1. Locations rows are grouped into schools by (name, primary building): repeated rows are one school.
  2. Demographics -> Locations by name: exact after normalising case and spacing; otherwise, for a Demographics name
     of 50 characters (the source cuts names there), the one Locations name it is the start of. A name that fits
     two or more schools stays unlinked.
  3. Capacity organisations (rows grouped by organisation name) -> Locations schools, one to one. Candidates are the
     Locations schools whose primary building is one of the organisation's buildings. Each pair is scored on:
       school number    the number in both names agrees ("P.S. 216 - K" / "P.S. 216 Arturo Toscanini")      +3
       words            share of name words in common, after expanding abbreviations (HS -> high school)  +2 x share
       school type      the name's type fits the Locations category (I.S. -> middle, P.S. -> elementary)  +1
       enrolment        the organisation's enrolment equals the school's Demographics enrolment (within 2%) +2
     Pairs are taken greedily from the highest score; a pair needs at least 1.5 to count, so organisations that are
     not schools (clinics, school safety, offices) stay unlinked.
The weights were set before the rules were scored against the hidden key (see LOG4.md).
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPORTS = HERE / "data" / "exports"
MIN_SCORE = 1.5
TRUNCATED = 50
ABBR = {"hs": ["high", "school"], "h": ["high"], "ms": ["middle", "school"], "is": ["intermediate", "school"],
        "jhs": ["junior", "high", "school"], "ps": ["public", "school"], "sch": ["school"], "acad": ["academy"],
        "prep": ["preparatory"], "tech": ["technical"], "sci": ["science"], "intl": ["international"],
        "comm": ["community"], "ctr": ["center"], "bx": ["bronx"], "bklyn": ["brooklyn"], "ldrshp": ["leadership"],
        "ed": ["education"], "coll": ["college"], "univ": ["university"], "&": ["and"]}
STOP = {"the", "of", "for", "and", "a", "at", "in", "school", "public", "x", "m", "k", "q", "r"}
TYPE_WORDS = {"elementary": {"ps", "p"}, "middle": {"is", "ms", "jhs", "i", "j"}, "high": {"hs", "high"}}
CATEGORY_TYPES = {"Elementary": {"elementary"}, "K-8": {"elementary", "middle"},
                  "Junior High-Intermediate-Middle": {"middle"}, "Secondary School": {"middle", "high"},
                  "High school": {"high"}, "K-12 all grades": {"elementary", "middle", "high"},
                  "Early Childhood": {"elementary"}}


def load(slice_):
    d = EXPORTS / slice_
    return tuple(json.loads((d / f"{n}.json").read_text(encoding="utf-8"))
                 for n in ("locations", "demographics", "capacity"))


def norm(name):
    return re.sub(r"\s+", " ", name.strip().lower())


def raw_tokens(name):
    s = norm(re.sub(r"\s*-\s*[mxkqr]\s*$", "", name, flags=re.I))
    s = re.sub(r"\b([pijm])\.\s?([sh])\.(\s?s\.)?", lambda m: m.group(1) + m.group(2) + ("s" if m.group(3) else ""), s)
    return re.findall(r"[a-z]+|\d+", s.replace("&", " and "))


def words(name):
    out = []
    for t in raw_tokens(name):
        out += ABBR.get(t, [t])
    return {t.lstrip("0") or "0" for t in out if t not in STOP and not t.isdigit()}


def number(name):
    """The school number in a name: 'P.S. 216 - K' -> 216, 'P.S. M079' -> 79, 'Q811 SPED' -> 811."""
    m = re.search(r"(?<![a-z0-9])[mxkqr]?0*(\d{1,3})(?![0-9])", name.lower())
    return int(m.group(1)) if m else None


def name_type(name):
    toks = raw_tokens(name)
    for typ, marks in TYPE_WORDS.items():
        if toks and (toks[0] in marks or (typ == "high" and "hs" in toks)):
            return typ
    return None


def enrol(x):
    return int(float(x)) if x not in (None, "") else None


def resolve(slice_):
    """Resolved schools for one slice: a list of dicts with the source rows (by index) each school was matched to."""
    return resolve_rows(*load(slice_), prefix=slice_)


def resolve_rows(loc, dem, cap, prefix="S"):
    """The same rules on rows already loaded (the B4 glue and the C4 converter call this on their own files)."""
    slice_ = prefix

    # 1. Locations schools
    schools, by_key = [], {}
    for i, r in enumerate(loc):
        k = (norm(r["location_name"]), r["primary_building_code"])
        if k not in by_key:
            by_key[k] = len(schools)
            schools.append({"school": f"{slice_}-S{len(schools) + 1:03d}", "name": r["location_name"],
                            "primary_building": r["primary_building_code"],
                            "category": r["location_category_description"], "loc_rows": [], "demo_row": None,
                            "cap_name": None, "cap_rows": []})
        schools[by_key[k]]["loc_rows"].append(i)

    # 2. Demographics -> Locations
    exact = {}
    for s in schools:
        exact.setdefault(norm(s["name"]), []).append(s)
    for j, r in enumerate(dem):
        n = norm(r["school_name"])
        hits = exact.get(n, [])
        if not hits and len(r["school_name"].strip()) >= TRUNCATED:
            hits = [s for s in schools if norm(s["name"]).startswith(n)]
        if len(hits) == 1 and hits[0]["demo_row"] is None:
            hits[0]["demo_row"] = j

    # 3. Capacity organisations -> Locations schools
    orgs = {}
    for i, r in enumerate(cap):
        o = orgs.setdefault(r["organization_name"], {"rows": [], "buildings": set(), "enrol": 0})
        o["rows"].append(i)
        o["buildings"].add(r["bldg_id"])
        o["enrol"] += enrol(r["org_enroll"]) or 0
    pairs = []
    for oname, o in orgs.items():
        on, ow, ot = number(oname), words(oname), name_type(oname)
        for s in schools:
            if s["primary_building"] not in o["buildings"]:
                continue
            score = 0.0
            sn = number(s["name"])
            if on is not None and on == sn:
                score += 3
            sw = words(s["name"])
            if ow and sw:
                score += 2 * len(ow & sw) / len(ow | sw)
            if ot and ot in CATEGORY_TYPES.get(s["category"], set()):
                score += 1
            if s["demo_row"] is not None and o["enrol"] > 0:
                d = enrol(dem[s["demo_row"]]["total_enrollment"])
                if d and abs(d - o["enrol"]) <= 0.02 * d:
                    score += 2
            if score >= MIN_SCORE:
                pairs.append((score, oname, s["school"]))
    taken_o, taken_s = set(), set()
    by_id = {s["school"]: s for s in schools}
    for score, oname, sid in sorted(pairs, key=lambda p: (-p[0], p[1], p[2])):
        if oname in taken_o or sid in taken_s:
            continue
        taken_o.add(oname), taken_s.add(sid)
        by_id[sid]["cap_name"] = oname
        by_id[sid]["cap_rows"] = orgs[oname]["rows"]
    unlinked = {"demographics": sorted(set(range(len(dem))) - {s["demo_row"] for s in schools}),
                "capacity_orgs": sorted(set(orgs) - taken_o)}
    return {"slice": slice_, "schools": schools, "unlinked": unlinked}


if __name__ == "__main__":
    for sl in ("D1", "D10", "BX"):
        r = resolve(sl)
        print(f"{sl}: {len(r['schools'])} schools, demographics linked "
              f"{sum(s['demo_row'] is not None for s in r['schools'])}, capacity linked "
              f"{sum(bool(s['cap_rows']) for s in r['schools'])}, unlinked capacity orgs {len(r['unlinked']['capacity_orgs'])}")
