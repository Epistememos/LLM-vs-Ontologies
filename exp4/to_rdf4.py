"""to_rdf4.py - C4's conversion of the three exports to RDF, plus the shared matching rules' links.

Every Locations, Demographics and Capacity row becomes a src: record with its fields as literals (format only). The
links between records come from match4's rules, the same matches B4's glue uses: each record the rules link to a
school gets 'src:ofSchool ex:<school>'; unlinked records get none. Everything else (authority, definitions) is the
rules' job (rules4.py).
Writes exp4/data/rdf/raw_<slice>.ttl. Run (from the repo root): python exp4/to_rdf4.py
"""
import json
import sys
from pathlib import Path

from rdflib import RDF, XSD, Graph, Literal, Namespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from match4 import resolve_rows  # noqa: E402

EX = Namespace("http://example.org/br#")  # the namespace exp1's SPARQL runner predeclares as ex:
SRC = Namespace("http://example.org/src#")
SLICES = ("D1", "D10", "BX")
TEXT = {"school_name", "poverty", "economic_need_index", "location_name", "primary_address_line_1",
        "primary_building_code", "geographical_district_code", "location_category_description", "grades_final_text",
        "managed_by_name", "bldg_id", "bldg_name", "organization_name"}


def lit(field, value):
    if field in TEXT:
        return Literal(value)
    return Literal(int(float(value)), datatype=XSD.integer)


def build(loc, dem, cap):
    """The raw graph for one set of exports."""
    res = resolve_rows(loc, dem, cap, prefix="sch")
    school_of = {"loc": {}, "demo": {}, "cap": {}}
    for s in res["schools"]:
        for i in s["loc_rows"]:
            school_of["loc"][i] = s["school"]
        if s["demo_row"] is not None:
            school_of["demo"][s["demo_row"]] = s["school"]
        for i in s["cap_rows"]:
            school_of["cap"][i] = s["school"]
    g = Graph()
    g.bind("ex", EX)
    g.bind("src", SRC)
    for kind, rows, cls in (("loc", loc, SRC.LocationRecord), ("demo", dem, SRC.DemographicRecord),
                            ("cap", cap, SRC.CapacityRecord)):
        for i, r in enumerate(rows):
            node = SRC[f"{kind}-{i + 1:04d}"]
            g.add((node, RDF.type, cls))
            for field, value in r.items():
                if value not in (None, ""):
                    g.add((node, SRC[field], lit(field, value)))
            if i in school_of[kind]:
                g.add((node, SRC.ofSchool, EX[school_of[kind][i]]))
    return g


def convert(slice_):
    d = HERE / "data" / "exports" / slice_
    loc, dem, cap = (json.loads((d / f"{n}.json").read_text(encoding="utf-8"))
                     for n in ("locations", "demographics", "capacity"))
    g = build(loc, dem, cap)
    out = HERE / "data" / "rdf" / f"raw_{slice_}.ttl"
    out.parent.mkdir(parents=True, exist_ok=True)
    g.serialize(out, format="turtle")
    return len(g)


if __name__ == "__main__":
    for sl in SLICES:
        print(f"  {sl}: {convert(sl)} triples")
