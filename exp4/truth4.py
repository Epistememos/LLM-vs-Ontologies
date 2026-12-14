"""truth4.py - Experiment 4's definitions and ground truth, computed from the hidden key (data/hidden/key_<slice>.json).

Never imported by a condition: it reads data/hidden/. The conditions get the same definitions in words (docs) and, for
B4 and C4, as code or rules built from the exports with imperfect name matching; this module uses the exact key.

Definitions (the docs state the same rules):
  school               a canonical school (DBN). Rows for organisations that are not schools (clinics, school safety,
                       offices) are not schools.
  has students in B    the school has a Capacity row at building B with enrolment above 0. (Capacity decides which
                       buildings a school uses.) A school with no such row uses only its primary building from the
                       Locations list.
  building closes      affected schools: schools with students in B. Displaced schools: affected schools with no
                       other building where they have students.
  enrolment            a school's total from Demographics (Demographics decides enrolment); a school with no
                       demographic row counts the sum of its Capacity enrolment.
  grade bands          elementary = K-5, middle = 6-8, high = 9-12, from Demographics (pre-K and 3-K excluded).
"""
import json
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
HIDDEN = HERE / "data" / "hidden"
SLICES = ("D1", "D10", "BX")
BANDS = {"elementary": ["grade_k"] + [f"grade_{g}" for g in range(1, 6)],
         "middle": [f"grade_{g}" for g in range(6, 9)],
         "high": [f"grade_{g}" for g in range(9, 13)]}


@lru_cache(maxsize=None)
def key(slice_):
    return json.loads((HIDDEN / f"key_{slice_}.json").read_text(encoding="utf-8"))


def schools(slice_):
    return key(slice_)["schools"]


def buildings_of(slice_, dbn):
    """Buildings where the school has students (Capacity); else its Locations primary building."""
    e = schools(slice_)[dbn]
    with_students = sorted({r["bldg_id"] for r in e["cap_rows"] if (r["org_enroll"] or 0) > 0})
    if with_students:
        return with_students
    return [e["primary_building"]] if e["primary_building"] else []


def affected(slice_, bldg):
    return sorted(d for d in schools(slice_) if bldg in buildings_of(slice_, d))


def displaced(slice_, bldg):
    return sorted(d for d in affected(slice_, bldg) if buildings_of(slice_, d) == [bldg])


def enrolment(slice_, dbn):
    e = schools(slice_)[dbn]
    if e.get("demo"):
        return e["demo"]["total_enrollment"]
    return sum(r["org_enroll"] or 0 for r in e["cap_rows"])


def demo_count(slice_, dbn, fields):
    """Sum of Demographics counts for one school; None when the school has no demographic row."""
    d = schools(slice_)[dbn].get("demo")
    return None if d is None else sum(d[f] or 0 for f in fields)


def names(slice_, dbn):
    """Every name the school carries in any source (for scoring answers given by name)."""
    e = schools(slice_)[dbn]
    return [n for n in e["loc_names"] + [e["demo_name"], e["cap_name"]] if n]


@lru_cache(maxsize=None)
def canonicalizer(slice_):
    """lower-cased name -> DBN, or 'ambiguous:<name>' when a name belongs to two or more schools in the slice."""
    owners = {}
    for dbn in schools(slice_):
        for n in names(slice_, dbn):
            owners.setdefault(n.strip().lower(), set()).add(dbn)
    return {n: (min(o) if len(o) == 1 else f"ambiguous:{n}") for n, o in owners.items()}
