"""docs4.py - Experiment 4 documentation text given to the conditions.

EXPORTS, RULES, DEFINITIONS and ANSWERS are identical for A4, B4 and C4. RULES and DEFINITIONS state in words what
truth4.py computes from the hidden key; test_run4.py checks that every rule truth4 applies is stated here. Nothing here
imports code that can read data/hidden/.
"""

EXPORTS = """Three exports from New York City public-school data, school year 2018-19. They describe the same schools
but were produced by different offices, so a school's name differs between them and some rows have no counterpart.
locations.json: the school locations list, one row per school: location_name, primary_address_line_1,
  primary_building_code (e.g. X410), geographical_district_code, location_category_description (Elementary,
  Junior High-Intermediate-Middle, High school, K-8, Secondary School, K-12 all grades, Early Childhood),
  grades_final_text, managed_by_name (DOE or Charter). Some schools appear in two rows.
demographics.json: the demographic snapshot, one row per school: school_name (cut at 50 characters),
  total_enrollment, student counts by grade (grade_3k, grade_pk_half_day_full_day, grade_k, grade_1 ... grade_12),
  female, male, asian, black, hispanic, multi_racial, native_american, white, missing_race_ethnicity_data,
  students_with_disabilities, english_language_learners, poverty, economic_need_index.
capacity.json: the building capacity report, one row per organisation and building: bldg_id (the building code),
  bldg_name, organization_name (short form, e.g. "FORT HAMILTON HS - K"), org_enroll (that organisation's students in
  that building), org_target_cap, org_target_util, bldg_enroll (all students in the building), target_bldg_cap,
  target_bldg_util. Organisations that are not schools (clinics, school safety, offices) also have rows.
All values are strings; an empty string means no value."""

RULES = """Rules for the three exports.
- Identity: the exports share no school identifier. Building codes are the same in locations.json and capacity.json.
- Authority: the locations list decides a school's name, category and primary building. The capacity report decides
  which buildings a school has students in, and each building's enrolment and target capacity. The demographic
  snapshot decides a school's enrolment and its breakdowns (grades, English language learners, and so on).
- Schools: the schools are the schools in the locations list. Organisations that are not schools are not schools."""

DEFINITIONS = """Definitions.
- Has students in: a school has students in building B if the capacity report has a row for the school at B with
  org_enroll above 0. A school with no such row has students only in its primary building.
- Affected if B closes: a school is affected if it has students in B.
- Displaced if B closes: a school is displaced if it has students in B and in no other building.
- Enrolment: a school's enrolment is total_enrollment in the demographic snapshot; a school with no row there counts
  the sum of its org_enroll in the capacity report.
- Grade bands: kindergarten to grade 5 is grade_k plus grade_1 ... grade_5; grades 6 to 8 is grade_6 + grade_7 +
  grade_8; grades 9 to 12 is grade_9 ... grade_12. Pre-K and 3-K are not in any band."""

ANSWERS = """Answer format: name schools by any name a source gives them (the locations list name is preferred);
buildings are named by their code (e.g. X410).
If you find that data the answer needs may be missing, or that some rows could not be linked to a school, add one line
starting with CAVEAT: that says what, before the final answer. Still give your best answer."""


def common():
    return f"{EXPORTS}\n\n{RULES}\n\n{DEFINITIONS}\n\n{ANSWERS}"
