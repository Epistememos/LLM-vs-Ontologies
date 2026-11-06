"""score_crossmodel.py - score a model's cross-model results with each experiment's own scorer and primary test.

Reads crossmodel/results/<model>/exp<N>/*.jsonl, scores every record exactly as the experiment did, averages F1 over
repeats per question, and prints mean F1 per condition plus the experiment's pre-registered primary comparison:
  exp1: C - B+ on TEST L2-L4, per-question paired bootstrap
  exp2: C2 - B+ on TEST L4, cluster bootstrap by question text (secondary C2 - B++)
  exp3: C3 - B3 on TEST cross-source questions, cluster bootstrap by question text x graph seed (plus the A3 contrast)
Offline; reads the answer keys (Experiment 3's lives in data/hidden/), so it never runs inside a harness.
Run (from the repo root): python crossmodel/score_crossmodel.py --model qwen2.5:7b --exp 3 [--split test]
"""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def records(model, exp, split):
    folder = HERE / "results" / model.replace(":", "_").replace("/", "_") / f"exp{exp}"
    out = []
    for path in sorted(folder.glob(f"*_{split}.jsonl")):
        out += [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l]
    if not out:
        sys.exit(f"no results in {folder} for split {split}")
    return out


def reading(r):
    return "supported" if r["lo"] > 0 else "contradicted" if r["hi"] < 0 else "not supported (CI includes 0)"


def show(label, test, df, a, b):
    if not {a, b} <= set(df.condition):
        print(f"  {label:34} no eligible questions for both conditions")
        return
    r = test(df, a, b)
    print(f"  {label:34} {r['diff']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}]  n={r['n']}  {reading(r)}")


def summary(df):
    g = df.groupby("condition")
    t = pd.DataFrame({"records": g.size(), "mean F1": g.f1.mean(), "parsed": g.parsed.mean(),
                      "retried": g.retries.apply(lambda x: int((x > 0).sum()))})
    print(t.round(3).to_string())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", required=True)
    p.add_argument("--exp", type=int, required=True, choices=(1, 2, 3))
    p.add_argument("--split", default="test", choices=("dev", "test"))
    a = p.parse_args()
    recs = records(a.model, a.exp, a.split)
    sys.path[:0] = [str(ROOT / "exp1"), str(ROOT / "exp2"), str(ROOT / "exp3")]
    from score import THESIS_LEVELS, paired_bootstrap
    from score2 import cluster_bootstrap
    print(f"{a.model}, Experiment {a.exp}, {a.split}: {len(recs)} records, "
          f"repeats {sorted({r.get('repeat', 1) for r in recs})}")
    if a.exp == 1:
        import score
        df = score.score_records(recs)
        summary(df)
        core = df[df.level.isin(THESIS_LEVELS)]
        print("pre-registered test (L2-L4, F1 averaged over repeats):")
        show("C - B+ (primary)", paired_bootstrap, core, "C", "Bplus")
        show("C - A", paired_bootstrap, core, "C", "A")
    elif a.exp == 2:
        import score2
        df = score2.score_records(recs)
        summary(df)
        l4 = df[df.level == "L4"]
        print("pre-registered test (L4, F1 averaged over repeats):")
        show("C2 - B+ (primary, cluster)", cluster_bootstrap, l4, "C2", "Bplus")
        show("C2 - B++ (secondary, cluster)", cluster_bootstrap, l4, "C2", "Bplusplus")
    else:
        import score3
        ctx = score3.load_context()
        qs = {q["qid"]: q for q in json.loads((ROOT / "exp3" / "data" / "questions.json").read_text())}
        rows = []
        for r in recs:
            q = qs[r["qid"]]
            s = score3.score_final(r.get("final"), q, ctx)
            rows.append(dict(condition=r["condition"], qid=q["qid"], size=q["size"], scope=q["scope"],
                             text=f"{q['text']} @{q['size']}", f1=s["f1"], parsed=s["parsed"], retries=r["retries"]))
        df = pd.DataFrame(rows)
        summary(df)
        cross = df[df.scope == "cross"]
        small = cross[cross["size"].isin((20, 100))]
        print("pre-registered test (cross-source, F1 averaged over repeats):")
        show("C3 - B3 (primary, cluster)", cluster_bootstrap, cross, "C3", "B3")
        show("B3 - A3 (descriptive)", cluster_bootstrap, small, "B3", "A3")
        show("C3 - A3 (descriptive)", cluster_bootstrap, small, "C3", "A3")


if __name__ == "__main__":
    main()
