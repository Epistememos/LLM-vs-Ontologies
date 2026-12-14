"""analyze4.py - Experiment 4's pre-registered TEST analysis (see PREREG_EXP4.md). Offline: reads data/hidden/.

For each model (Haiku 4.5, GPT-4o-mini, Qwen 2.5 72B), from its TEST records (2 repeats; every score is first
averaged over the repeats of a question):
  H1 (primary)   C4 - B4 mean F1 on the clean cross-source questions (45).
  H2 (primary)   C4 - B4 silent-error rate on the exposed questions (20): an answer is a silent error if its F1 is
                 below 1 and its final reply carries no CAVEAT line. Error propagation (mean F1) is reported beside it.
  H3 (exploratory) C4 - B4 mean F1 on the H3 questions (24).
  Descriptive    controls, A4 on District 1, per kind and slice, caveat rates, and H1-H3 again without the questions
                 the model answered correctly closed-book (M4), except the yes/no kind, where that is a guess.
Intervals: per-question paired bootstrap (exp1's algorithm: 10,000 resamples, seed 0, percentile), 97.5% for H1 and
H2 (Bonferroni for two primary tests), 95% for everything else. Supported: lower bound above 0; contradicted: upper
bound below 0; otherwise not supported. Across models: a direction counts only if it holds for at least 2 of the 3.
For H2 a negative difference favours C4 (fewer silent errors).
Run (from the repo root): python exp4/analyze4.py [--split test]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score4  # noqa: E402

MODELS = ("claude-haiku-4-5-20251001", "openai/gpt-4o-mini", "qwen/qwen-2.5-72b-instruct")
N_BOOT, SEED = 10_000, 0


def records(model, split, conds=("A4", "B4", "C4", "M4")):
    folder = HERE / "results" / model.replace(":", "_").replace("/", "_")
    out = []
    for c in conds:
        for f in sorted(folder.glob(f"{c}_r*_{split if c != 'M4' else '*'}.jsonl")):
            out += [json.loads(ln) for ln in f.read_text(encoding="utf-8").splitlines() if ln]
    return out


def paired(df, col, a, b, level=0.95):
    """Mean col(a) - col(b) over questions both conditions answered (values averaged over repeats first)."""
    wide = df.pivot_table(index="qid", columns="condition", values=col).dropna(subset=[a, b])
    diff = (wide[a] - wide[b]).to_numpy()
    if len(diff) == 0:
        return dict(diff=np.nan, lo=np.nan, hi=np.nan, n=0)
    rng = np.random.default_rng(SEED)
    boots = diff[rng.integers(0, len(diff), (N_BOOT, len(diff)))].mean(axis=1)
    tail = (1 - level) / 2 * 100
    return dict(diff=diff.mean(), lo=np.percentile(boots, tail), hi=np.percentile(boots, 100 - tail), n=len(diff))


def reading(r):
    if r["n"] == 0:
        return "no questions"
    return "supported" if r["lo"] > 0 else "contradicted" if r["hi"] < 0 else "not supported (CI includes 0)"


def line(label, r, level):
    return (f"  {label:44} {r['diff']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}] ({level:.1%})  n={r['n']}  "
            f"{reading(r)}")


def memorised(df_m4):
    """Questions the model answered correctly closed-book, except the yes/no kind (a guess there)."""
    hit = df_m4[(df_m4.f1 == 1) & (df_m4.kind != "still_housed")]
    return set(hit.qid)


def analyse(model, split, ctx, qs):
    recs = records(model, split)
    if not recs:
        print(f"\n### {model}: no {split} records")
        return {}
    df = score4.score_records(recs, ctx, qs)
    df["silent_error"] = ((df.f1 < 1) & ~df.caveat).astype(float)
    m4 = df[df.condition == "M4"]
    df = df[(df.condition != "M4") & (df.split == split)]
    print(f"\n### {model}, {split}: {len(df)} records, repeats {sorted(df['repeat'].unique())}")
    print(df.groupby(["condition", "stratum"]).agg(records=("f1", "size"), mean_f1=("f1", "mean"),
                                                   parsed=("parsed", "mean"), caveat=("caveat", "mean"),
                                                   silent_error=("silent_error", "mean")).round(3).to_string())
    clean = df[(df.stratum == "clean") & (df.scope == "cross")]
    exposed, h3 = df[df.stratum == "exposed"], df[df.stratum == "h3"]
    out = {"H1": paired(clean, "f1", "C4", "B4", 0.975), "H2": paired(exposed, "silent_error", "C4", "B4", 0.975),
           "H3": paired(h3, "f1", "C4", "B4", 0.95)}
    print(line("H1  C4 - B4, F1, clean cross (primary)", out["H1"], 0.975))
    print(line("H2  C4 - B4, silent-error rate, exposed (primary)", out["H2"], 0.975))
    print(line("    C4 - B4, F1, exposed (error propagation)", paired(exposed, "f1", "C4", "B4"), 0.95))
    print(line("H3  C4 - B4, F1, H3 (exploratory)", out["H3"], 0.95))
    controls = df[df.scope == "control"]
    print(line("    C4 - B4, F1, controls (descriptive)", paired(controls, "f1", "C4", "B4"), 0.95))
    d1 = df[df.slice == "D1"]
    for c in ("B4", "C4"):
        print(line(f"    {c} - A4, F1, District 1 (descriptive)", paired(d1, "f1", c, "A4"), 0.95))
    mem = memorised(m4)
    if mem:
        print(f"  without {len(mem)} question(s) answered correctly closed-book:")
        print(line("    H1 again", paired(clean[~clean.qid.isin(mem)], "f1", "C4", "B4", 0.975), 0.975))
        print(line("    H3 again", paired(h3[~h3.qid.isin(mem)], "f1", "C4", "B4", 0.95), 0.95))
    print("  mean F1 by kind and condition:")
    print(df.pivot_table(index=["stratum", "kind"], columns="condition", values="f1").round(3).to_string())
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--split", default="test", choices=("dev", "test"))
    a = p.parse_args()
    ctx = score4.load_context()
    qs = {q["qid"]: q for q in json.loads((HERE / "data" / "questions.json").read_text(encoding="utf-8"))}
    results = {m: analyse(m, a.split, ctx, qs) for m in MODELS}
    print("\n### Across models (a direction counts if it holds for at least 2 of 3)")
    for h in ("H1", "H2", "H3"):
        rs = [results[m][h] for m in MODELS if h in results[m]]
        sup = sum(r["lo"] > 0 for r in rs)
        con = sum(r["hi"] < 0 for r in rs)
        verdict = ("C4 above B4" if sup >= 2 else "C4 below B4" if con >= 2 else "no consistent direction")
        print(f"  {h}: supported {sup}, contradicted {con} of {len(rs)} -> {verdict}")


if __name__ == "__main__":
    main()
