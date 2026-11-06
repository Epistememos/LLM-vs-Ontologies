"""run_crossmodel.py - re-run a frozen experiment's questions with an open model served by local Ollama.

Nothing frozen is edited: this swaps ollama_llm.call in for exp1's llm.call at runtime and then calls each
experiment's own harness functions (prompts, tools, sandboxes, retry budget and parsing unchanged). Results are
written one record at a time to crossmodel/results/<model>/exp<N>/<condition>_r<repeat>_<split>.jsonl, so an
interrupted run resumes where it stopped. The experiments' own results/ folders are never written.

Run (from the repo root), one experiment per process:
  python crossmodel/run_crossmodel.py --model qwen2.5:7b --exp 3 --split dev --dry-run
  python crossmodel/run_crossmodel.py --model qwen2.5:7b --exp 3 --split test --repeats 3
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "exp1")]
import ollama_llm  # noqa: E402

CONDITIONS = {1: ("A", "B", "Bplus", "C"), 2: ("Bplus", "Bplusplus", "C2"), 3: ("A3", "B3", "C3")}
SINGLE_CALL = {"A", "A3"}   # no retry: one call per question


def load_harness(exp):
    """Import the experiment's harness and point exp1's llm.call at the local model. Returns run(cond, q, k), qs()."""
    os.environ.setdefault("ANTHROPIC_API_KEY", "unused-local-model")  # exp2 builds an (unused) client at import
    import llm
    import common
    llm.call, llm.MODEL = ollama_llm.call, ollama_llm.MODEL
    if exp == 1:
        import run_A
        import run_B
        import run_C

        def run(cond, q, k):
            if cond == "A":
                return run_A.run(q)
            if cond == "C":
                return run_C.run(q)
            return common.solve_with_retry(cond, run_B.system_prompt(q["size"], cond == "Bplus"), q, run_B.execute)

        def questions(cond, split, sizes):
            return common.load_questions(sizes, split)

        def system(cond, n):
            return {"A": run_A.system_prompt, "C": run_C.system_prompt}.get(
                cond, lambda m: run_B.system_prompt(m, cond == "Bplus"))(n)
    else:
        sys.path.insert(0, str(ROOT / f"exp{exp}"))
        mod = __import__("run2" if exp == 2 else "run3")   # run3 installs the hidden-data guard

        def run(cond, q, k):
            return mod.run(cond, q) if exp == 2 else mod.run(cond, q, k)

        def questions(cond, split, sizes):
            if cond == "A3":
                sizes = tuple(s for s in sizes if s in mod.A3_SIZES)
            return mod.load_questions(sizes, split)

        def system(cond, n):
            return mod.system_prompt(cond, n)
    return run, questions, system, common.question_prompt


def out_path(model, exp, cond, k, split):
    return HERE / "results" / ollama_llm._safe(model) / f"exp{exp}" / f"{cond}_r{k}_{split}.jsonl"


def dry_run(exp, conds, split, sizes, repeats, questions, system, question_prompt):
    print(f"model {ollama_llm.MODEL}, context cap {ollama_llm.MAX_CTX:,} tokens, {repeats} repeat(s), split {split}")
    total = 0
    for cond in conds:
        qs = questions(cond, split, sizes)
        calls = len(qs) * (1.0 if cond in SINGLE_CALL else 1.2) * repeats
        total += calls
        print(f"{cond}: {len(qs)} questions, ~{calls:.0f} calls")
        for n in sorted({q['size'] for q in qs}):
            sub = [q for q in qs if q["size"] == n]
            fits = [ollama_llm.context_for(system(cond, n), [{"role": "user", "content": question_prompt(q)}])
                    for q in sub]
            over = sum(f[2] for f in fits)
            print(f"  size {n}: {len(sub)} questions, prompt ~{max(f[1] for f in fits):,} tokens, "
                  f"window {max(f[0] for f in fits):,}" + (f", {over} OVER the cap" if over else ", fits"))
    print(f"total ~{total:.0f} calls; local model, $0 API cost")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", required=True, help="Ollama model name, e.g. qwen2.5:7b")
    p.add_argument("--exp", type=int, required=True, choices=(1, 2, 3))
    p.add_argument("--conditions", nargs="*", help="default: all of the experiment's conditions")
    p.add_argument("--split", default="dev", choices=("dev", "test"))
    p.add_argument("--size", default="all", help="20, 100, 500 or all")
    p.add_argument("--repeats", type=int, default=1)
    p.add_argument("--max-ctx", type=int, default=32768, help="largest context window to request")
    p.add_argument("--think", choices=("default", "on", "off"), default="default")
    p.add_argument("--limit", type=int, help="first N questions per condition (smoke tests)")
    p.add_argument("--dry-run", action="store_true", help="count questions and context sizes; call nothing")
    a = p.parse_args()
    ollama_llm.MODEL, ollama_llm.MAX_CTX = a.model, a.max_ctx
    ollama_llm.THINK = {"default": None, "on": True, "off": False}[a.think]
    conds = a.conditions or CONDITIONS[a.exp]
    assert set(conds) <= set(CONDITIONS[a.exp]), f"experiment {a.exp} conditions: {CONDITIONS[a.exp]}"
    sizes = (20, 100, 500) if a.size == "all" else (int(a.size),)
    run, questions, system, question_prompt = load_harness(a.exp)
    if a.dry_run:
        return dry_run(a.exp, conds, a.split, sizes, a.repeats, questions, system, question_prompt)
    if a.model not in ollama_llm.list_models():
        sys.exit(f"{a.model} is not pulled into Ollama; run: ollama pull {a.model}")
    for k in range(1, a.repeats + 1):
        ollama_llm.REPEAT = k
        for cond in conds:
            qs = questions(cond, a.split, sizes)[:a.limit]
            path = out_path(a.model, a.exp, cond, k, a.split)
            path.parent.mkdir(parents=True, exist_ok=True)
            done = {json.loads(l)["qid"] for l in path.read_text(encoding="utf-8").splitlines()} if path.exists() else set()
            todo = [q for q in qs if q["qid"] not in done]
            print(f"exp{a.exp} {cond} repeat {k}: {len(todo)} to run ({len(done)} already done)", flush=True)
            for i, q in enumerate(todo, 1):
                t0 = time.time()
                rec = run(cond, q, k)
                rec.update(condition=cond, repeat=k, model=a.model)
                with path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec) + "\n")
                print(f"  [{i}/{len(todo)}] {q['qid']} {time.time() - t0:.0f}s"
                      f"{' error: ' + str(rec.get('error'))[:60] if rec.get('error') else ''}", flush=True)


if __name__ == "__main__":
    main()
