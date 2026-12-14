"""fetch4.py - download and freeze the NYC Open Data snapshot for Experiment 4 (schools).

Downloads every row of each source dataset for school year 2018-19 from the public Socrata API (no key needed),
writes it to exp4/data/raw/<name>.json with rows sorted and keys ordered, and records each file's sha256, row count
and download time in exp4/data/raw/MANIFEST.json. The live datasets change; the experiment only ever reads this
snapshot. Re-running overwrites the snapshot, so it is run once, before pre-registration.

Run (from the repo root): python exp4/fetch4.py
"""
import datetime as dt
import hashlib
import json
import urllib.parse
import urllib.request
from pathlib import Path

RAW = Path(__file__).resolve().parent / "data" / "raw"
API = "https://data.cityofnewyork.us/resource/{}.json"
PAGE = 50000

# name: (dataset id, filter, title) - one school year everywhere. The capacity snapshot dated 2019-12-18 reports
# 2018-19 enrolment (it matches the 2018-19 demographic totals exactly for 1,456 of 1,671 schools), so the year is
# 2018-19 for all three sources (see LOG4.md).
HIDDEN = RAW.parent / "hidden"
# The 2018-19 Locations list has no DBN; the 2019-20 list has DBN, location code and BEDS side by side, so it is the
# ID crosswalk behind the answer key. It is written to data/hidden/ and never shown to any condition.
HIDDEN_SOURCES = {"crosswalk"}
SOURCES = {
    "crosswalk": ("wg9x-4ke6", None, "2019 - 2020 School Locations (DOE LCGMS), used only as the hidden ID crosswalk"),
    "locations": ("9ck8-hj3u", None, "2018 - 2019 School Locations (DOE LCGMS)"),
    "demographics": ("c7ru-d68s", "year='2018-19'", "2017-18 - 2021-22 Demographic Snapshot, 2018-19 rows"),
    "capacity": ("gkd7-3vk7", "data_as_of='2019-12-18T00:00:00.000'",
                 "Enrollment Capacity And Utilization Reports, snapshot of 2019-12-18 (2018-19 enrolment)"),
}


def fetch(ds, where):
    rows, offset = [], 0
    while True:
        p = {"$limit": PAGE, "$offset": offset, "$order": ":id"}
        if where:
            p["$where"] = where
        with urllib.request.urlopen(API.format(ds) + "?" + urllib.parse.urlencode(p), timeout=300) as r:
            page = json.loads(r.read())
        rows += page
        if len(page) < PAGE:
            return rows
        offset += PAGE


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    HIDDEN.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for name, (ds, where, title) in SOURCES.items():
        rows = fetch(ds, where)
        rows = sorted(({k: r[k] for k in sorted(r)} for r in rows), key=lambda r: json.dumps(r, sort_keys=True))
        text = json.dumps(rows, indent=1, ensure_ascii=False) + "\n"
        path = (HIDDEN if name in HIDDEN_SOURCES else RAW) / f"{name}.json"
        path.write_text(text, encoding="utf-8", newline="\n")
        manifest[name] = {"dataset": ds, "title": title, "filter": where, "rows": len(rows),
                          "file": path.relative_to(RAW.parent).as_posix(),
                          "url": f"https://data.cityofnewyork.us/d/{ds}",
                          "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                          "downloaded_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        print(f"{name:13} {ds}  {len(rows):6} rows  {manifest[name]['sha256'][:16]}")
    (RAW / "MANIFEST.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
