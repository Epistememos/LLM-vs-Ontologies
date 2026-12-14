"""rules4.py - C4's rules: derive the canonical school graph from the raw records and materialize the definitions.

SPARQL CONSTRUCT rules, applied stratum by stratum, each to a fixpoint; a rule using negation sits in a later stratum
than everything it negates over (the engine is exp3's, copied). The authority rules and definitions are the same as in
glue4.py (B4); the links between records come from the shared matching rules (to_rdf4.py).
Writes exp4/data/rdf/materialized_<slice>.ttl. Run (from the repo root): python exp4/rules4.py
"""
from pathlib import Path

from rdflib import Graph, Namespace
from rdflib.namespace import OWL, RDF, RDFS, XSD

HERE = Path(__file__).resolve().parent
EX = Namespace("http://example.org/br#")  # the namespace exp1's SPARQL runner predeclares as ex:
SRC = Namespace("http://example.org/src#")
NS = {"ex": EX, "src": SRC, "rdf": RDF, "rdfs": RDFS, "owl": OWL, "xsd": XSD}
ONTOLOGY = HERE / "ontology4.ttl"
E = "http://example.org/br#"
SLICES = ("D1", "D10", "BX")
DEMO_COUNTS = ["grade_3k", "grade_pk_half_day_full_day", "grade_k"] + [f"grade_{g}" for g in range(1, 13)] + \
              ["female", "male", "asian", "black", "hispanic", "multi_racial", "native_american", "white",
               "missing_race_ethnicity_data", "students_with_disabilities", "english_language_learners",
               "poverty", "economic_need_index"]
BANDS = {"elementaryStudents": ["grade_k"] + [f"grade_{g}" for g in range(1, 6)],
         "middleStudents": [f"grade_{g}" for g in range(6, 9)],
         "highStudents": [f"grade_{g}" for g in range(9, 13)]}
BUILDING = f'BIND(IRI(CONCAT("{E}bldg-", ?code)) AS ?b)'


def band_rule(prop, fields):
    vs = " ".join(f"ex:{f} ?{f} ;" for f in fields).rstrip(" ;")
    return f"CONSTRUCT {{ ?s ex:{prop} ?n }} WHERE {{ ?s {vs} . BIND({' + '.join('?' + f for f in fields)} AS ?n) }}"


STRATA = [
    ("schools and names (locations list authoritative for name, category, primary building)", [
        "CONSTRUCT { ?s a ex:School } WHERE { ?r a src:LocationRecord ; src:ofSchool ?s . }",
        """CONSTRUCT { ?s ex:name ?n ; ex:locationName ?n } WHERE { ?r a src:LocationRecord ; src:ofSchool ?s ;
             src:location_name ?n . }""",
        "CONSTRUCT { ?s ex:name ?n } WHERE { ?r a src:DemographicRecord ; src:ofSchool ?s ; src:school_name ?n . }",
        "CONSTRUCT { ?s ex:name ?n } WHERE { ?r a src:CapacityRecord ; src:ofSchool ?s ; src:organization_name ?n . }",
        """CONSTRUCT { ?s ex:category ?c } WHERE { ?r a src:LocationRecord ; src:ofSchool ?s ;
             src:location_category_description ?c . }""",
        f"""CONSTRUCT {{ ?s ex:primaryBuilding ?b . ?b a ex:Building ; ex:code ?code }} WHERE {{
             ?r a src:LocationRecord ; src:ofSchool ?s ; src:primary_building_code ?code . {BUILDING} }}""",
    ]),
    ("buildings (capacity report authoritative for building enrolment and capacity)", [
        f"""CONSTRUCT {{ ?b a ex:Building ; ex:code ?code ; ex:enrolment ?n }} WHERE {{
             ?r a src:CapacityRecord ; src:bldg_id ?code ; src:bldg_enroll ?n . {BUILDING} }}""",
        f"""CONSTRUCT {{ ?b ex:targetCapacity ?n }} WHERE {{
             ?r a src:CapacityRecord ; src:bldg_id ?code ; src:target_bldg_cap ?n . {BUILDING} }}""",
        f"""CONSTRUCT {{ ?s ex:studentsPerCapacityIn ?b }} WHERE {{ ?r a src:CapacityRecord ; src:ofSchool ?s ;
             src:bldg_id ?code ; src:org_enroll ?e . FILTER(?e > 0) {BUILDING} }}""",
    ]),
    ("demographic counts (demographic snapshot authoritative for enrolment and its breakdowns)", [
        """CONSTRUCT { ?s ex:enrolment ?n ; ex:hasDemographics true } WHERE { ?r a src:DemographicRecord ;
             src:ofSchool ?s ; src:total_enrollment ?n . }""",
    ] + [f"CONSTRUCT {{ ?s ex:{f} ?v }} WHERE {{ ?r a src:DemographicRecord ; src:ofSchool ?s ; src:{f} ?v . }}"
         for f in DEMO_COUNTS] + [band_rule(p, fs) for p, fs in BANDS.items()]),
    ("fallbacks and unmatched records (negation)", [
        """CONSTRUCT { ?s ex:hasStudentsIn ?b } WHERE { ?s ex:studentsPerCapacityIn ?b . }""",
        """CONSTRUCT { ?s ex:hasStudentsIn ?b } WHERE { ?s a ex:School ; ex:primaryBuilding ?b .
             FILTER NOT EXISTS { ?s ex:studentsPerCapacityIn ?x } }""",
        """CONSTRUCT { ?s ex:enrolment ?n } WHERE { ?s a ex:School . FILTER NOT EXISTS { ?s ex:hasDemographics true }
             { SELECT ?s (SUM(?e) AS ?n) WHERE { ?r a src:CapacityRecord ; src:ofSchool ?s ; src:org_enroll ?e . }
               GROUP BY ?s } }""",
        """CONSTRUCT { ?r a src:Unmatched } WHERE { ?r a ?c . VALUES ?c { src:DemographicRecord src:CapacityRecord }
             FILTER NOT EXISTS { ?r src:ofSchool ?s } }""",
    ]),
    ("building closure", [
        "CONSTRUCT { ?s ex:affectedIfCloses ?b } WHERE { ?s ex:hasStudentsIn ?b . }",
    ]),
    ("displaced (negation)", [
        """CONSTRUCT { ?s ex:displacedIfCloses ?b } WHERE { ?s ex:hasStudentsIn ?b .
             FILTER NOT EXISTS { ?s ex:hasStudentsIn ?b2 . FILTER(?b2 != ?b) } }""",
    ]),
]


def materialize(g):
    """Apply every stratum to a fixpoint, in order. Returns {stratum: (rounds, triples added)}."""
    stats = {}
    for name, rules in STRATA:
        rounds = added = 0
        while True:
            rounds += 1
            new = {t for q in rules for t in g.query(q, initNs=NS) if t not in g}
            if not new:
                break
            for t in new:
                g.add(t)
            added += len(new)
        stats[name] = (rounds, added)
    return stats


def load_materialized(slice_):
    g = Graph()
    g.parse(HERE / "data" / "rdf" / f"raw_{slice_}.ttl")
    g.parse(ONTOLOGY)
    return g, materialize(g)


if __name__ == "__main__":
    import time
    for sl in SLICES:
        t0 = time.time()
        g, stats = load_materialized(sl)
        g.serialize(HERE / "data" / "rdf" / f"materialized_{sl}.ttl", format="turtle")
        print(f"  {sl}: {len(g)} triples, {sum(a for _, a in stats.values())} derived, {time.time() - t0:.1f}s")
