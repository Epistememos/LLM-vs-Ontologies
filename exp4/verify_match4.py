"""verify_match4.py - score match4's entity resolution against the hidden key. Offline only: reads data/hidden/.

For each slice and each link (Demographics -> Locations, Capacity -> Locations), counts links that are correct, wrong
(linked to another school), missed (a true link exists but match4 made none) and correctly absent.
Run (from the repo root): python exp4/verify_match4.py
"""
import json
from pathlib import Path

import match4

HIDDEN = Path(__file__).resolve().parent / "data" / "hidden"


def check(slice_):
    key = json.loads((HIDDEN / f"key_{slice_}.json").read_text(encoding="utf-8"))["schools"]
    loc2dbn = {i: d for d, e in key.items() for i in e["loc_rows"]}
    demo_of = {d: e.get("demo_row") for d, e in key.items()}
    cap_of = {d: frozenset(r["row"] for r in e["cap_rows"]) for d, e in key.items()}
    res = match4.resolve(slice_)
    out = {"demographics": dict(correct=0, wrong=0, missed=0, absent=0),
           "capacity": dict(correct=0, wrong=0, missed=0, absent=0)}
    errors = []
    for s in res["schools"]:
        dbn = loc2dbn.get(s["loc_rows"][0])
        if dbn is None:
            continue  # a Locations row the key cannot link; not scored
        for link, got, true in (("demographics", s["demo_row"], demo_of[dbn]),
                                ("capacity", frozenset(s["cap_rows"]) or None, cap_of[dbn] or None)):
            if got is None and true is None:
                out[link]["absent"] += 1
            elif got is None:
                out[link]["missed"] += 1
                errors.append((link, "missed", s["name"], None))
            elif got == true:
                out[link]["correct"] += 1
            else:
                out[link]["wrong"] += 1
                errors.append((link, "wrong", s["name"], s["cap_name"] if link == "capacity" else got))
    return out, errors


def main():
    for sl in ("D1", "D10", "BX"):
        out, errors = check(sl)
        for link, c in out.items():
            linked = c["correct"] + c["wrong"]
            should = c["correct"] + c["wrong"] + c["missed"]
            print(f"{sl:4} {link:13} correct {c['correct']:4}  wrong {c['wrong']:3}  missed {c['missed']:3}  "
                  f"absent {c['absent']:3}  | precision {c['correct'] / max(1, linked):.1%}  "
                  f"recall {c['correct'] / max(1, should):.1%}")
        for e in errors[:6]:
            print("       ", e)


if __name__ == "__main__":
    main()
