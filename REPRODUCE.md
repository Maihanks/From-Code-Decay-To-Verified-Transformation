# REPRODUCE.md

How to regenerate the numbers reported in *"SEQ-REFACTOR: Dependency-Aware Scheduling for
Multi-Smell Refactoring"* from a clean checkout. README.md maps every paper table and section to
the files named here.

There are two levels of reproduction:

- **Statistics from committed data** (§1, seconds, offline). Every number in RQ1-RQ3 is recomputed
  from the committed per-subject data under `evaluation/`. This is the quickest way to check the
  paper.
- **Re-running the experiments** (§2-§6). This regenerates the committed data itself from the
  seeded corpus. Deterministic counters reproduce exactly. Wall-clock timings depend on hardware.

## Tool versions

- Python 3.12, managed by [uv](https://docs.astral.sh/uv/) (`uv.lock` pins every dependency)
- A full JDK 17 or newer (`javac` must be available). Verified with Temurin 17 and 21. If your
  default `java` is older, set `JAVA_HOME`.
- Gradle 9.7.1, downloaded by the checked-in `jvm-sidecar/gradlew` wrapper
- Maven 3.9+ only for the tap4j subject's dependency copy (§6)

```bash
uv sync --group dev
(cd jvm-sidecar && ./gradlew build)
uv run pytest -q            # 172 passed, 0 skipped when the sidecar is built
```

## 1. Paper statistics from committed data (RQ1-RQ3)

```bash
make h1-safety              # = uv run python -m seqrefactor.eval.h1_safety_check
```

This writes `evaluation/H1_SAFETY.md` (full audit trail) and `evaluation/table_h1_safety.csv`.
Expected values:

| Paper claim | Value in `H1_SAFETY.md` | Source data |
|---|---|---|
| §7.1 H1, SEQ vs unordered | W = 6, p = 0.0416 (normal approximation), exact p = 0.125, r = 1.0, mean difference 0.96; 3 positive / 0 negative / 25 zero | `evaluation/table2_ablation.csv` |
| §7.1 SEQ vs impact-only | mean difference 7.54, p = 5.5×10⁻⁶ | same |
| §7.2 H2, SEQ vs topology-only early quality | W = 90, p = 0.00092, r = 0.978, mean difference 10.75, CI [5.50, 16.54] | `evaluation/phase4_e1_raw_runs.json` (default weights) |
| §7.3 H3, session graph-maintenance cost | n = 22 sessions, p = 4.8×10⁻⁷; median speed-up 3.44x, mean 4.12x, IQR [2.10, 5.14], bootstrap CI of the median [2.29, 4.87] | `evaluation/table4_efficiency.csv` |
| §7.3 Table 6 | 2401.7 vs 1.65 edge derivations per step, 1.90 vs 0.20 ms per step, over 167 paired steps; step-level Spearman ρ (size vs speed-up) = 0.77 | same |
| Holm adjustment over H1-H3 | H1 0.042, H2 0.0018, H3 1.4×10⁻⁶ | the three tests above |

Per-strategy means for Table 4 (violations / validity):

```bash
uv run python -c "
import csv, statistics as st, collections as c
g = c.defaultdict(list)
for r in csv.DictReader(open('evaluation/table2_ablation.csv')): g[r['strategy']].append(r)
for k, v in sorted(g.items()):
    print(k, round(st.mean(float(x['cascading_violations']) for x in v), 2),
          round(st.mean(float(x['ordering_validity']) for x in v), 2))
"
```

Table 5 and the quality-weight sensitivity analysis are read directly from
`evaluation/table_impact_ablation.csv` and `evaluation/table_quality_sensitivity.csv`.

**Composition of the RQ3 data.** `table4_efficiency.csv` holds two sets of sessions, told apart
by the `subject` column:

1. Five synthetic size-sweep sessions, `synthetic_V10` to `synthetic_V200` (44 paired steps).
   These reproduce exactly from current code (§5). The V = 200 first-step value, 38,416 = 196²,
   comes from this half.
2. Seventeen corpus sessions (123 paired steps): the 15 `synth_*` subjects,
   `pilot_checkout_v1` and `notification_mixed_v1`. They were recorded on an earlier state of the
   corpus, before the `conflict_*` family was added and before severity was decorrelated from
   dependency role (§5).

The paper's 22 sessions and 167 steps are these 5 + 17 sessions and 44 + 123 steps.

## 2. Regenerate the controlled corpus (optional)

The corpus is committed under `datasets/synthetic/`. This regenerates it byte for byte from the
master seed:

```bash
uv run python -c "
from seqrefactor.synth.build_corpus import build_corpus, write_corpus_md
build_corpus(); write_corpus_md()
"
```

## 3. RQ1: the strategy ablation (Table 4)

```bash
uv run seqrefactor results --config configs/synthetic.yaml --out /tmp/seq-results
```

This runs 28 subjects × the configured strategies × up to 10 steps with the deterministic
baseline generator and the real sidecar, then writes `table2_ablation.*`, `table3_depmass.*`,
`table4_efficiency.*` and `SUMMARY.md` to the output directory. Each cell runs in its own
temporary copy, so the checked-in corpus is not modified. Budget well over 30 minutes; every step
is a real compile-and-test cycle. The committed raw reports are in
`datasets/synthetic/example_run/`. `uv run seqrefactor run` runs only the matrix.

The open-source check of §7.1 uses `configs/opensource.yaml` (`json_java_v1`, 12 steps); its
committed run is `datasets/opensource/json_java_v1/example_run/`.

## 4. RQ2: impact-weight ablation and quality-weight sensitivity (Table 5)

This driver calls `Orchestrator.run_one()` directly, so it needs a scratch copy of the corpus:

```bash
cp -r datasets/synthetic /tmp/scratch_synthetic
uv run python -m seqrefactor.eval.run_phase4_e1_e2 --scratch-corpus /tmp/scratch_synthetic \
    --out-dir /tmp/seq-rq2
```

This writes `phase4_e1_raw_runs.json`, `table_impact_ablation.*` and
`table_quality_sensitivity.*`. Five full sweeps run, one per impact weighting.

## 5. RQ3: incremental vs from-scratch maintenance (Table 6)

Synthetic size sweep. This reproduces the `synthetic_V*` rows exactly in every deterministic
counter column:

```bash
uv run python -c "
from pathlib import Path
from seqrefactor.eval import tables as eval_tables
from seqrefactor.eval.complexity import run_scaling_study
records = run_scaling_study(module_sizes=[10, 25, 50, 100, 200], max_steps_per_size=10,
                            repeats=7, seed=20260101)
eval_tables.table4_efficiency(records, out_dir=Path('/tmp/seq-rq3'))
"
```

Corpus sessions:

```bash
uv run python -c "
from seqrefactor.eval.complexity import run_corpus_study
print(len(run_corpus_study(max_steps_per_subject=10, repeats=7)))
"
```

On the current 28-subject corpus this yields 266 rows, not the committed 246, because the corpus
changed after the committed corpus rows were measured (see §1). If you replace the corpus rows
with a fresh run, re-run `make h1-safety` and expect the RQ3 aggregates to move.

`make rq3-current` does this re-run without touching the paper's data: it writes
`evaluation/table4_efficiency_current_corpus.*` (current corpus rows plus the committed
`synthetic_V*` rows) and `evaluation/RQ3_CURRENT_CORPUS.md` (median session speed-up about 2x,
p ≈ 0.001 on the current corpus alone; wall-clock figures vary by a few tenths between runs).

**Known limitation of the corpus sessions.** Only the first step of each corpus session uses the
manifest's hand-declared edges. Every later step rebuilds the surviving smells' edges with the
Table 2 rules and structural containment, in both modes, so manifest edges those rules do not
derive are dropped. For example, `notification_mixed_v1` loses its 2-cycle and records four steps,
and `pilot_checkout_v1` loses two of its eight edges. Both modes always see the same graph, so the
from-scratch vs. incremental comparison is still like for like, but after step 0 the sessions do not
follow the manifest graphs exactly. Keeping the manifest edges would change the corpus rows and
therefore the RQ3 numbers.

The equivalence of the two modes, which RQ3 depends on, is checked by
`uv run pytest tests/property -q`. It holds by construction for every corpus state.

## 6. RQ4 and the tap4j subject

RQ4 (§7.4, Table 3) was run in a fork of the coding-agent harness of Pietukhin and Polášek
([hpietukhin/refactoring-with-llms](https://github.com/hpietukhin/refactoring-with-llms)), with
SEQ-REFACTOR added as a fourth planner. The agent runs, their aggregation and the planner cost
measurements live there, not in this repository.

The offline comparison of planner orders on the same tap4j case (17 Organic smells, no LLM calls)
is `evaluation/compare_tap4j_ordering.py`. It must be run from the harness's Python environment,
and its output is committed as `evaluation/tap4j_ordering_comparison.json`.

To run SEQ-REFACTOR's own pipeline on the tap4j 4.4.2 core module:

```bash
mvn -B -f datasets/opensource/tap4j_4_4_2/tap4j/pom.xml dependency:copy-dependencies \
    -DincludeScope=runtime
uv run seqrefactor run --config configs/tap4j.yaml --out /tmp/seq-tap4j
```

The committed six-step run is in `datasets/opensource/tap4j_4_4_2/example_run/`.

## LLM generator (supplementary)

The LLM generator needs `OPENAI_API_KEY` in `.env`. The paper's experiments do not use it. The
small LLM runs under `evaluation/llm_pilot/` and `evaluation/llm_eval_modest/` are supplementary.
