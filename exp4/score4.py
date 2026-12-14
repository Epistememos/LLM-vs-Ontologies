"""score4.py - score Experiment 4 answers. Reads data/hidden/ (answer key and school key), so it runs only outside the
harness, never inside a condition.

Set answers: any name a source gives the school counts (locations list, demographic snapshot or capacity report
name, case and spacing ignored), and so do the setups' school IDs (sch-S017, or its IRI), mapped through the shared
matching rules to the locations row they stand for. A name two schools share counts as wrong, like an unknown name.
Numbers and booleans use exp1's exact-match scoring. Each record also keeps whether its final reply carried a CAVEAT.
Run (from the repo root): python exp4/score4.py --model claude-haiku-4-5-20251001 [--split dev|test]
"""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "exp1"), str(HERE)]
import match4  # noqa: E402
import truth4 as T  # noqa: E402
from score import score_one  # noqa: E402

ID_RE = re.compile(r"(?:^|[#/:])(sch-S\d{3})$", re.I)   # sch-S017, ex:sch-S017, or the full IRI


def load_context():
    """Everything the scorer needs from data/hidden/, read once."""
    answers = json.loads((T.HIDDEN / "answers.json").read_text(encoding="utf-8"))
    canon, valid = {}, {}
    for sl in T.SLICES:
        c = dict(T.canonicalizer(sl))
        loc2dbn = {i: d for d, e in T.schools(sl).items() for i in e["loc_rows"]}
        for s in match4.resolve_rows(*match4.load(sl), prefix="sch")["schools"]:
            dbn = loc2dbn.get(s["loc_rows"][0])
            c[s["school"].lower()] = dbn or f"unlinked:{s['school']}"
        canon[sl] = c
        valid[sl] = set(T.schools(sl))
    return {"answers": answers, "canon": canon, "valid": valid}


def to_dbn(x, canon):
    s = str(x).strip().strip("<>").strip()
    m = ID_RE.search(s)
    key = (m.group(1) if m else s).lower()
    return canon.get(key, f"unknown:{key}")


def score_final(final, q, ctx):
    gold = ctx["answers"][q["qid"]]["answer"]
    if q["answer_type"] != "set" or final is None:
        return score_one(final, q["answer_type"], gold, ctx["valid"][q["slice"]])
    items = final.get("answer")
    items = items if isinstance(items, list) else [items]
    mapped = {"answer_type": final.get("answer_type"),
              "answer": [to_dbn(x, ctx["canon"][q["slice"]]) for x in items if x is not None]}
    return score_one(mapped, "set", gold, ctx["valid"][q["slice"]])


def score_records(records, ctx, questions):
    import pandas as pd
    rows = []
    for r in records:
        q = questions[r["qid"]]
        s = score_final(r.get("final"), q, ctx)
        rows.append(dict(model=r.get("model"), condition=r["condition"], qid=q["qid"], slice=q["slice"],
                         kind=q["kind"], scope=q["scope"], stratum=q["stratum"], split=q["split"],
                         text=f"{q['text']} @{q['slice']}", repeat=r.get("repeat", 1), f1=s["f1"],
                         parsed=s["parsed"], retries=r.get("retries", 0), caveat=bool(r.get("caveat")),
                         involves_missed=bool(ctx["answers"][q["qid"]]["involves_missed"])))
    return pd.DataFrame(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", required=True)
    p.add_argument("--split", default="dev", choices=("dev", "test"))
    a = p.parse_args()
    folder = HERE / "results" / a.model.replace(":", "_").replace("/", "_")
    records = [json.loads(ln) for f in sorted(folder.glob(f"*_{a.split}.jsonl"))
               for ln in f.read_text(encoding="utf-8").splitlines() if ln]
    if not records:
        sys.exit(f"no results in {folder} for split {a.split}")
    qs = {q["qid"]: q for q in json.loads((HERE / "data" / "questions.json").read_text(encoding="utf-8"))}
    df = score_records(records, load_context(), qs)
    g = df.groupby(["condition", "stratum"])
    print(g.agg(records=("f1", "size"), mean_f1=("f1", "mean"), parsed=("parsed", "mean"),
                caveat=("caveat", "mean")).round(3).to_string())


if __name__ == "__main__":
    main()
