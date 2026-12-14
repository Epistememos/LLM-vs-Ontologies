"""glue4.py - B4's glue library over the three exports (standard library + match4).

    from glue4 import Schools4
    g = Schools4("locations.json", "demographics.json", "capacity.json")

The rows are resolved into schools by match4's rules (the same matches C4's graph is built from). Every name a
source gives a school resolves to it with g.resolve(name). Authority rules: Locations decides a school's name,
category and primary building; Capacity decides which buildings a school has students in and building enrolment and
capacity; Demographics decides school enrolment and its breakdowns. Rows the rules could not link to any school are
listed by g.unlinked().
"""
import json

from match4 import resolve_rows

BANDS = {"elementary": ["grade_k"] + [f"grade_{g}" for g in range(1, 6)],
         "middle": [f"grade_{g}" for g in range(6, 9)],
         "high": [f"grade_{g}" for g in range(9, 13)]}
TEXT_FIELDS = {"school_name", "poverty", "economic_need_index"}


def _int(x):
    return int(float(x)) if x not in (None, "") else None


class Schools4:
    def __init__(self, locations="locations.json", demographics="demographics.json", capacity="capacity.json"):
        loc, dem, cap = (json.load(open(f, encoding="utf-8")) for f in (locations, demographics, capacity))
        res = resolve_rows(loc, dem, cap, prefix="sch")
        self._unlinked_demo = [dem[i]["school_name"] for i in res["unlinked"]["demographics"]]
        self._unlinked_orgs = res["unlinked"]["capacity_orgs"]

        self.name, self.category, self.primary_building, self.demo, self.cap_name = {}, {}, {}, {}, {}
        self._names, self._cap_rows, self._loc_rows, self._demo_row = {}, {}, {}, {}
        for s in res["schools"]:
            sid = s["school"]
            self.name[sid] = s["name"]
            self.category[sid] = s["category"]
            self.primary_building[sid] = s["primary_building"]
            self.cap_name[sid] = s["cap_name"]
            d = dem[s["demo_row"]] if s["demo_row"] is not None else None
            self.demo[sid] = None if d is None else {k: (v if k in TEXT_FIELDS else _int(v)) for k, v in d.items()}
            self._cap_rows[sid] = [cap[i] for i in s["cap_rows"]]
            self._loc_rows[sid] = [loc[i] for i in s["loc_rows"]]
            self._demo_row[sid] = d
            for n in {s["name"], s["cap_name"], d["school_name"] if d else None} - {None}:
                self._names.setdefault(n.strip().lower(), set()).add(sid)

        self._buildings = {}
        for r in cap:  # a building's rows repeat its figures; some rows (e.g. pre-K centres) leave them empty
            b = self._buildings.setdefault(r["bldg_id"], {"name": r["bldg_name"], "enrolment": None,
                                                          "target_capacity": None})
            for k, field in (("enrolment", "bldg_enroll"), ("target_capacity", "target_bldg_cap")):
                if b[k] is None:
                    b[k] = _int(r[field])

    # ---- identity
    def schools(self):
        return sorted(self.name)

    def resolve(self, name):
        """School ID for any name a source gives it (KeyError if unknown or shared by two schools)."""
        hits = self._names.get(name.strip().lower(), set())
        if len(hits) != 1:
            raise KeyError(f"{name!r} names {'no' if not hits else len(hits)} schools")
        return next(iter(hits))

    def names_of(self, sid):
        return sorted(n for n, s in self._names.items() if sid in s)

    def records(self, sid):
        """Every raw row linked to the school, as in the exports: {"locations": [...], "demographics": row or None,
        "capacity": [...]} (the same rows C4's graph links with src:ofSchool)."""
        return {"locations": [dict(r) for r in self._loc_rows[sid]],
                "demographics": dict(self._demo_row[sid]) if self._demo_row[sid] else None,
                "capacity": [dict(r) for r in self._cap_rows[sid]]}

    def unlinked(self):
        """Rows the matching rules could not link to any school in the locations list."""
        return {"demographics": list(self._unlinked_demo), "capacity_organisations": list(self._unlinked_orgs)}

    # ---- buildings
    def buildings(self):
        return sorted(self._buildings)

    def building_enrolment(self, bldg):
        return self._buildings[bldg]["enrolment"]

    def building_capacity(self, bldg):
        return self._buildings[bldg]["target_capacity"]

    def buildings_of(self, sid):
        """Buildings where the school has students (Capacity); with no such row, its primary building."""
        with_students = sorted({r["bldg_id"] for r in self._cap_rows[sid] if (_int(r["org_enroll"]) or 0) > 0})
        if with_students:
            return with_students
        return [self.primary_building[sid]] if self.primary_building[sid] else []

    def schools_in(self, bldg):
        """Schools with students in the building (the schools affected if it closes)."""
        return [s for s in self.schools() if bldg in self.buildings_of(s)]

    def displaced_if_closes(self, bldg):
        """Schools with students in the building and in no other building."""
        return [s for s in self.schools_in(bldg) if self.buildings_of(s) == [bldg]]

    def schools_with_primary_building(self, bldg):
        return [s for s in self.schools() if self.primary_building[s] == bldg]

    # ---- enrolment (Demographics; a school with no demographic row counts its Capacity enrolment)
    def enrolment(self, sid):
        if self.demo[sid]:
            return self.demo[sid]["total_enrollment"]
        return sum(_int(r["org_enroll"]) or 0 for r in self._cap_rows[sid])

    def band(self, sid, band):
        """Students in 'elementary' (K-5), 'middle' (6-8) or 'high' (9-12); None with no demographic row."""
        d = self.demo[sid]
        return None if d is None else sum(d[f] or 0 for f in BANDS[band])
