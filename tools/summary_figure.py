"""summary_figure.py - one figure with every study's pre-registered comparisons and their confidence intervals.

Recomputes each difference from the committed TEST results with the study's own bootstrap (no API calls), checks it
against the published value, and writes notebook/summary_ci.png. Rows: Experiments 1-3 (Haiku 4.5), the cross-model
re-run's ontology-vs-equivalent-code test (Experiment 3's C3 - B3) for each of its five models, and Experiment 4's H1
for each of its three models (97.5% intervals, as pre-registered). Experiment 4's H2 is a silent-error rate, not F1,
so it is not on this axis.
Run (from the repo root): python tools/summary_figure.py
"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "exp1"), str(ROOT / "exp2"), str(ROOT / "exp3"), str(ROOT / "exp4"),
                str(ROOT / "crossmodel")]
import analyze3  # noqa: E402  (scoring reads the answer keys in data/hidden/, offline only)
import analyze4  # noqa: E402
import score3  # noqa: E402
import score4  # noqa: E402
import score_crossmodel  # noqa: E402
from score import THESIS_LEVELS, paired_bootstrap  # noqa: E402
from score2 import cluster_bootstrap  # noqa: E402

OUT = ROOT / "notebook" / "summary_ci.png"
SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
PRIMARY, OTHER = "#2a78d6", "#8c8a82"   # validated: >= 3:1 on the surface, CVD-separated; grey = secondary by design
CROSS_MODELS = [("llama3.2:3b", "Llama 3.2 3B"), ("meta-llama/llama-3.1-8b-instruct", "Llama 3.1 8B"),
                ("mistralai/mistral-small-3.2-24b-instruct", "Mistral 24B"), ("qwen/qwen-2.5-72b-instruct", "Qwen 72B"),
                ("openai/gpt-4o-mini", "GPT-4o-mini")]
EXP4_MODELS = [("claude-haiku-4-5-20251001", "Haiku 4.5"), ("openai/gpt-4o-mini", "GPT-4o-mini"),
               ("qwen/qwen-2.5-72b-instruct", "Qwen 72B")]
PUBLISHED_CROSS = {"Llama 3.2 3B": (0.007, -0.136, 0.159), "Llama 3.1 8B": (0.103, -0.018, 0.222),
                   "Mistral 24B": (-0.125, -0.240, -0.012), "Qwen 72B": (-0.053, -0.121, 0.008),
                   "GPT-4o-mini": (-0.016, -0.144, 0.121)}
PUBLISHED_EXP4 = {"Haiku 4.5": (0.000, 0.000, 0.000), "GPT-4o-mini": (-0.243, -0.363, -0.134),
                  "Qwen 72B": (-0.089, -0.178, -0.022)}


def cross_model_c3_b3(model):
    """Experiment 3's primary test on a cross-model run, exactly as score_crossmodel.py computes it."""
    ctx = score3.load_context()
    qs = {q["qid"]: q for q in json.loads((ROOT / "exp3" / "data" / "questions.json").read_text())}
    rows = []
    for r in score_crossmodel.records(model, 3, "test"):
        q = qs[r["qid"]]
        s = score3.score_final(r.get("final"), q, ctx)
        rows.append(dict(condition=r["condition"], qid=q["qid"], scope=q["scope"], text=f"{q['text']} @{q['size']}",
                         f1=s["f1"]))
    df = pd.DataFrame(rows)
    return cluster_bootstrap(df[df.scope == "cross"], "C3", "B3")


def exp4_h1(model, ctx, qs):
    """Experiment 4's H1 for one model, exactly as analyze4.py computes it."""
    df = score4.score_records(analyze4.records(model, "test"), ctx, qs)
    df = df[(df.condition != "M4") & (df.split == "test")]
    return analyze4.paired(df[(df.stratum == "clean") & (df.scope == "cross")], "f1", "C4", "B4", 0.975)


def comparisons():
    s1 = pd.read_csv(ROOT / "exp1" / "results" / "scores_test.csv")
    core1 = s1[s1.level.isin(THESIS_LEVELS)]
    s2 = pd.read_csv(ROOT / "exp2" / "results" / "scores_test.csv")
    l4 = s2[s2.level == "L4"]
    rows3, _, _ = analyze3.load()
    per_q = rows3.groupby(["condition", "qid", "size", "scope", "text"], as_index=False).f1.mean()
    per_q["text"] = per_q["text"] + " @" + per_q["size"].astype(str)
    cross = per_q[per_q.scope == "cross"]
    small = cross[cross["size"].isin((20, 100))]
    rows = [  # (group, label, result, pre-registered primary?, published value)
        ("Experiments 1-3, Haiku 4.5", "Exp 1: C − B+  (ontology vs documented code)",
         paired_bootstrap(core1, "C", "Bplus"), True, (-0.005, -0.055, 0.055)),
        ("Experiments 1-3, Haiku 4.5", "Exp 1: C − A  (ontology vs LLM alone)",
         paired_bootstrap(core1, "C", "A"), False, (0.163, 0.083, 0.250)),
        ("Experiments 1-3, Haiku 4.5", "Exp 2: C2 − B+  (rule ontology vs prose)",
         cluster_bootstrap(l4, "C2", "Bplus"), True, (0.026, 0.000, 0.071)),
        ("Experiments 1-3, Haiku 4.5", "Exp 2: C2 − B++  (rule ontology vs Python helpers)",
         cluster_bootstrap(l4, "C2", "Bplusplus"), False, (0.000, 0.000, 0.000)),
        ("Experiments 1-3, Haiku 4.5", "Exp 3: C3 − B3  (resolving ontology vs resolving Python)",
         cluster_bootstrap(cross, "C3", "B3"), True, (0.000, 0.000, 0.000)),
        ("Experiments 1-3, Haiku 4.5", "Exp 3: C3 − A3  (resolving ontology vs LLM alone)",
         cluster_bootstrap(small, "C3", "A3"), False, (0.532, 0.377, 0.687)),
        ("Experiments 1-3, Haiku 4.5", "Exp 3: B3 − A3  (resolving Python vs LLM alone)",
         cluster_bootstrap(small, "B3", "A3"), False, (0.532, 0.377, 0.687)),
    ]
    for model, name in CROSS_MODELS:
        rows.append(("Cross-model re-run: ontology vs equivalent code (Exp 3's C3 − B3)", f"{name}: C3 − B3",
                     cross_model_c3_b3(model), True, PUBLISHED_CROSS[name]))
    ctx4 = score4.load_context()
    qs4 = {q["qid"]: q for q in json.loads((ROOT / "exp4" / "data" / "questions.json").read_text(encoding="utf-8"))}
    for model, name in EXP4_MODELS:
        rows.append(("Experiment 4, real data: ontology vs equivalent code (H1, 97.5% CI)", f"{name}: C4 − B4",
                     exp4_h1(model, ctx4, qs4), True, PUBLISHED_EXP4[name]))
    return rows


def main():
    rows = comparisons()
    for group, label, r, _, pub in rows:
        got = tuple(round(float(r[k]), 3) for k in ("diff", "lo", "hi"))
        assert got == pub, f"{label}: computed {got}, published {pub}"
        print(f"{label:60} {got[0]:+.3f} [{got[1]:+.3f}, {got[2]:+.3f}]  matches the write-up")

    plt.rcParams.update({"figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
                         "axes.edgecolor": GRID, "xtick.color": INK2, "ytick.color": INK, "text.color": INK,
                         "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    # layout top to bottom, with a header row above each group
    layout, y, groups = [], 0, []
    for group in dict.fromkeys(g for g, *_ in rows):
        groups.append((group, y))
        y += 1
        for row in (r for r in rows if r[0] == group):
            layout.append((y, row))
            y += 1
        y += 0.4
    n = y
    fig, ax = plt.subplots(figsize=(11, 0.36 * n + 1.4))
    for yy, (group, label, r, primary, _) in layout:
        color = PRIMARY if primary else OTHER
        ax.plot([r["lo"], r["hi"]], [yy, yy], color=color, lw=2, solid_capstyle="round")
        ax.plot(r["diff"], yy, "o", ms=8, color=color, mec=SURFACE, mew=2)
        ax.text(max(r["hi"], r["diff"], 0) + 0.02, yy, f"{r['diff']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}]",
                va="center", fontsize=8.5, color=INK2)
    for group, gy in groups:  # a header row inside the plot, above each group's rows
        ax.text(-0.45, gy, group, va="center", ha="left", fontsize=9.5, fontweight="bold", color=INK)
    ax.set_yticks([yy for yy, _ in layout], [row[1] for _, row in layout], fontsize=9)
    for tick, (_, row) in zip(ax.get_yticklabels(), layout):
        tick.set_fontweight("bold" if row[3] else "normal")
    ax.set_ylim(n - 0.2, -0.8)
    ax.axvline(0, color=INK2, lw=1)
    ax.set_xlim(-0.47, 1.15)
    ax.grid(axis="x", color=GRID); ax.set_axisbelow(True)
    ax.set_xlabel("difference in mean F1 (TEST), with bootstrap CI (95%; Experiment 4: 97.5%)")
    ax.plot([], [], "o-", color=PRIMARY, label="pre-registered primary test")
    ax.plot([], [], "o-", color=OTHER, label="secondary or descriptive comparison")
    ax.legend(frameon=False, fontsize=8.5, ncol=2, loc="lower left", bbox_to_anchor=(0, 1.0))
    fig.suptitle("The ontology never beat equivalent code; on real data it was worse for two of three models.  "
                 "Grounded vs the LLM alone: large gains.", x=0.01, ha="left", fontsize=10.5)
    plt.tight_layout()
    fig.savefig(OUT, dpi=130)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
