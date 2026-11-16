"""RQ3 re-run on the current 28-subject corpus (supplementary to paper Section 7.3).

The paper's RQ3 statistics come from ``evaluation/table4_efficiency.csv``: 17
corpus sessions recorded on an earlier state of the corpus (before the
``conflict_*`` subjects were added) plus five synthetic size-sweep sessions.
This driver repeats the corpus measurement on the current corpus with
``eval.complexity.run_corpus_study`` (offline, from each subject's manifest
graph), keeps the five committed size-sweep sessions unchanged, and writes:

- ``evaluation/table4_efficiency_current_corpus.{csv,md,tex}``: the current
  corpus rows followed by the committed ``synthetic_V*`` rows, in the same
  format as ``table4_efficiency.csv``;
- ``evaluation/RQ3_CURRENT_CORPUS.md``: the paper's RQ3 statistics computed on
  the current corpus alone and on the current corpus plus the size sweep.

Edge-derivation counts are deterministic. Wall-clock columns are not: they are
sub-millisecond on small subjects, so speed-ups move by a few tenths between
runs. ``evaluation/table4_efficiency.csv`` is not modified.

Run with ``make rq3-current`` (= ``uv run python -m seqrefactor.eval.rq3_current_corpus``).
"""

from __future__ import annotations

import csv
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

from seqrefactor.datasets import list_subjects
from seqrefactor.eval import tables as eval_tables
from seqrefactor.eval.complexity import run_corpus_study
from seqrefactor.eval.stats import paired_test

EVAL_DIR = Path(__file__).resolve().parent.parent.parent / "evaluation"
COMMITTED_TABLE4 = EVAL_DIR / "table4_efficiency.csv"
OUT_STEM = "table4_efficiency_current_corpus"
REPORT_PATH = EVAL_DIR / "RQ3_CURRENT_CORPUS.md"
SEED = 20260101


def _analyse(rows: list[dict[str, str]]) -> dict[str, float]:
    totals: dict[str, dict[str, float]] = defaultdict(lambda: {"from_scratch": 0.0, "incremental": 0.0})
    steps: dict[tuple[str, str], dict[str, dict[str, str]]] = defaultdict(dict)
    for r in rows:
        totals[r["subject"]][r["strategy"]] += float(r["wall_clock_seconds"])
        steps[(r["subject"], r["step_index"])][r["strategy"]] = r
    sessions = sorted(s for s, t in totals.items() if t["from_scratch"] != t["incremental"])
    scratch = [totals[s]["from_scratch"] for s in sessions]
    incremental = [totals[s]["incremental"] for s in sessions]
    speedups = np.array([a / b for a, b in zip(scratch, incremental)])
    test = paired_test(scratch, incremental, direction="greater", seed=SEED)
    rng = np.random.default_rng(SEED)
    medians = np.median(rng.choice(speedups, size=(2000, len(speedups)), replace=True), axis=1)
    pairs = [d for d in steps.values() if "from_scratch" in d and "incremental" in d]
    timed = [d for d in pairs if float(d["incremental"]["wall_clock_seconds"]) > 0]
    rho = stats.spearmanr(
        [int(d["from_scratch"]["module_size"]) for d in timed],
        [float(d["from_scratch"]["wall_clock_seconds"]) / float(d["incremental"]["wall_clock_seconds"]) for d in timed],
    ).statistic
    return {
        "sessions": len(sessions),
        "paired_steps": len(pairs),
        "median": float(np.median(speedups)),
        "mean": float(speedups.mean()),
        "q1": float(np.percentile(speedups, 25)),
        "q3": float(np.percentile(speedups, 75)),
        "ci_low": float(np.quantile(medians, 0.025)),
        "ci_high": float(np.quantile(medians, 0.975)),
        "statistic": float(test.statistic) if test.statistic is not None else float("nan"),
        "p": float(test.p_value) if test.p_value is not None else float("nan"),
        "r": float(test.effect_size_r) if test.effect_size_r is not None else float("nan"),
        "scratch_derivations": float(np.mean([float(d["from_scratch"]["edge_touches"]) for d in pairs])),
        "inc_derivations": float(np.mean([float(d["incremental"]["edge_touches"]) for d in pairs])),
        "scratch_ms": 1000 * float(np.mean([float(d["from_scratch"]["wall_clock_seconds"]) for d in pairs])),
        "inc_ms": 1000 * float(np.mean([float(d["incremental"]["wall_clock_seconds"]) for d in pairs])),
        "rho": float(rho),
    }


def _per_session(rows: list[dict[str, str]]) -> list[tuple[str, int, float]]:
    totals: dict[str, dict[str, float]] = defaultdict(lambda: {"from_scratch": 0.0, "incremental": 0.0})
    counts: dict[str, int] = defaultdict(int)
    for r in rows:
        totals[r["subject"]][r["strategy"]] += float(r["wall_clock_seconds"])
        counts[r["subject"]] += 1
    out = [(s, counts[s] // 2, t["from_scratch"] / t["incremental"]) for s, t in totals.items()]
    return sorted(out, key=lambda x: x[2])


def main() -> None:
    records = run_corpus_study(max_steps_per_subject=10, repeats=7)
    with tempfile.TemporaryDirectory() as tmp:
        eval_tables.table4_efficiency(records, out_dir=Path(tmp))
        current = list(csv.DictReader((Path(tmp) / "table4_efficiency.csv").open(encoding="utf-8")))
    sweep = [
        r for r in csv.DictReader(COMMITTED_TABLE4.open(encoding="utf-8"))
        if r["subject"].startswith("synthetic_V")
    ]
    combined = current + sweep

    int_cols = {"step_index", "module_size", "vertex_touches", "edge_touches",
                "heap_operations", "order_renumbering_operations"}
    typed = [
        {k: int(v) if k in int_cols else float(v) if k == "wall_clock_seconds" else v for k, v in r.items()}
        for r in combined
    ]
    eval_tables.emit_table(
        typed, OUT_STEM,
        "Incremental vs. from-scratch maintenance cost on the current 28-subject corpus "
        "(plus the committed size-sweep sessions)",
        "tab:efficiency-current", EVAL_DIR,
    )

    corpus_only = _analyse(current)
    with_sweep = _analyse(combined)
    recorded = {r["subject"] for r in current}
    no_step = sorted({Path(s).name for s in map(str, list_subjects())} - recorded)

    def row(label: str, a: dict[str, float]) -> str:
        return (
            f"| {label} | {a['sessions']} | {a['paired_steps']} | {a['median']:.2f}x | {a['mean']:.2f}x | "
            f"[{a['q1']:.2f}, {a['q3']:.2f}] | [{a['ci_low']:.2f}, {a['ci_high']:.2f}] | "
            f"{a['statistic']:.1f} | {a['p']:.3g} | {a['r']:.3f} | "
            f"{a['scratch_derivations']:.1f} vs {a['inc_derivations']:.2f} | "
            f"{a['scratch_ms']:.3f} vs {a['inc_ms']:.3f} | {a['rho']:.2f} |"
        )

    lines = [
        "# RQ3 on the current 28-subject corpus (supplementary)",
        "",
        "Generated by `seqrefactor/eval/rq3_current_corpus.py` (`make rq3-current`). The paper's RQ3 "
        "numbers come from `table4_efficiency.csv` (see `H1_SAFETY.md`); this file repeats the corpus "
        "measurement on the current corpus. Data: `table4_efficiency_current_corpus.csv`.",
        "",
        "Speed-up = from-scratch / incremental session wall-clock time. Wilcoxon: one-sided paired "
        "signed-rank test over sessions. CI: percentile bootstrap of the median (2000 resamples, "
        f"seed {SEED}). rho: Spearman correlation of module size and per-step speed-up, step level. "
        "Wall-clock values vary by a few tenths between runs; edge derivations are exact.",
        "",
        "| Data | Sessions | Paired steps | Median | Mean | IQR | 95% CI of median | W | p | r "
        "| Derivations / step | ms / step | rho |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        row("Current corpus only", corpus_only),
        row("Current corpus + 5 size-sweep sessions", with_sweep),
        "",
        "Paper (committed `table4_efficiency.csv`): 22 sessions, 167 steps, median 3.44x, mean 4.12x, "
        "IQR [2.10, 5.14], CI [2.29, 4.87], p = 4.8e-7, 2401.7 vs 1.6 derivations, 1.90 vs 0.20 ms, rho = 0.77.",
        "",
        f"Corpus subjects that record no step: {', '.join(no_step) if no_step else 'none'} "
        "(its whole graph is a prerequisite cycle, so nothing is ever eligible).",
        "",
        "## Per-session speed-up (current corpus)",
        "",
        "| Subject | Steps | Speed-up |",
        "| --- | --- | --- |",
    ]
    lines += [f"| {s} | {n} | {x:.2f}x |" for s, n, x in _per_session(current)]
    lines += [
        "",
        "The one-step subjects (the `conflict_*` family and the pilot, 2-7 smells) are slightly slower "
        "incrementally: at that size the bookkeeping costs more than the few pairs it saves. Every "
        "multi-step generated subject is faster, and the gain grows with module size.",
        "",
    ]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(row("current corpus only", corpus_only))
    print(row("current corpus + sweep", with_sweep))
    print(f"wrote {REPORT_PATH} and evaluation/{OUT_STEM}.{{csv,md,tex}}")


if __name__ == "__main__":
    main()
