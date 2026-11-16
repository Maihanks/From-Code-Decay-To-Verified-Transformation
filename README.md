# SEQ-REFACTOR

**Dependency-aware scheduling for multi-smell refactoring.**

This repository is the implementation and replication package for the paper
*"SEQ-REFACTOR: Dependency-Aware Scheduling for Multi-Smell Refactoring"*.

When a module carries several code smells, the order of the fixes matters: fixing one smell can
remove, introduce or alter the structure another smell depends on, and the highest-impact fix is
not always safe to apply first. SEQ-REFACTOR keeps the two concerns apart:

- **Feasibility.** Must-fix-before rules between the detected smells form a prerequisite graph
  `Gp = (V, Ep)`. A smell is eligible only when all of its prerequisites are resolved.
- **Priority.** A normalised impact score built from coupling, complexity and co-occurrence ranks
  only the eligible smells.

A priority-queue variant of Kahn's algorithm produces the agenda. Genuine cycles are isolated with
Tarjan's algorithm and escalated to a developer, not broken arbitrarily. After each accepted fix
the scheduler re-plans, and the dependency graph is updated only where the fix changed it.

## Contents

- [Headline results](#headline-results)
- [Paper-to-repository map](#paper-to-repository-map)
- [How it works](#how-it-works)
- [Repository layout](#repository-layout)
- [Getting started](#getting-started)
- [Running](#running)
- [Testing](#testing)
- [Datasets](#datasets)
- [Supplementary material not reported in the paper](#supplementary-material-not-reported-in-the-paper)
- [Scope and limitations](#scope-and-limitations)
- [Configuration and secrets](#configuration-and-secrets)
- [License](#license)

## Headline results

All numbers below are recomputed from committed data by `make h1-safety`
([`evaluation/H1_SAFETY.md`](evaluation/H1_SAFETY.md)); see [REPRODUCE.md](REPRODUCE.md).

| RQ | Question | Result (28 controlled subjects) |
|---|---|---|
| RQ1 Safety | Does dependency-aware scheduling reduce prerequisite violations? | SEQ-REFACTOR and every other prerequisite-respecting strategy: 0 violations, ordering validity 1.00. Impact-only: 7.54 violations per subject, validity 0.13 (p < 10⁻⁵). The prespecified test against unordered execution (3 untied subjects) gives p = 0.042 by normal approximation, but the exact p is 0.125, so H1 is directionally supported, not established. |
| RQ2 Early quality | Among safe orders, does impact-forward selection improve early quality? | Higher than topology-only: Wilcoxon W = 90, p = 0.0009, rank-biserial r = 0.98, mean difference 10.75 (95% CI [5.50, 16.54]). Holds in all 8 quality-weighting/normalisation combinations. |
| RQ3 Efficiency | Does incremental maintenance cut graph-maintenance cost without changing the plan? | Identical graphs and agendas at every step. Median session speed-up 3.44x (mean 4.12x, IQR [2.10, 5.14], 95% CI [2.29, 4.87]), p = 4.8×10⁻⁷. Per step: 1.6 vs 2,401.7 edge derivations, 0.20 vs 1.90 ms. |
| RQ4 Agentic transfer (exploratory) | How does SEQ-REFACTOR compare with the DAPS, TopS and BeFS planners in an LLM coding-agent harness? | Using the https://anonymous.4open.science/r/refactoring-with-llms-1CC8/, five runs per planner on one tap4j case: no planner significantly better on any agent metric. BeFS stalled with a smell still open in 2 of 5 runs; SEQ-REFACTOR completed every run. |

## Paper-to-repository map

| Paper | Repository |
|---|---|
| §3.1 smell-dependency graph, Table 2 prerequisite catalogue (R1-R5) | [`seqrefactor/graph/rules.py`](seqrefactor/graph/rules.py) (`PRECEDENCE_RULES`), [`seqrefactor/graph/builder.py`](seqrefactor/graph/builder.py) (catalogue edges between co-located instances plus structural containment; every edge records its rule) |
| §3.2 impact score, Eqs. (1)-(2), α = β = 0.4, γ = 0.2 | [`seqrefactor/order/impact.py`](seqrefactor/order/impact.py) |
| §3.3 discounted objective J(π), Eqs. (3)-(4) | [`seqrefactor/order/search_based.py`](seqrefactor/order/search_based.py) (`objective`, and the genetic search comparator that maximises it) |
| §3.4 outcome measures (CVR, ordering validity, early quality) | [`seqrefactor/model.py`](seqrefactor/model.py) (`RunReport`), [`seqrefactor/report.py`](seqrefactor/report.py) |
| §4 Algorithm 1, heap key (Impact, Ms, id), Tarjan escalation; Proposition 1 | [`seqrefactor/order/orderer.py`](seqrefactor/order/orderer.py); safety guarded by [`tests/golden/test_ordering.py`](tests/golden/test_ordering.py) |
| §5 incremental graph maintenance; Proposition 2 | [`seqrefactor/graph/incremental.py`](seqrefactor/graph/incremental.py); equivalence with a from-scratch rebuild enforced by [`tests/property/`](tests/property/) |
| Fig. 3 execution loop (detect, build, order, retrieve, generate, verify, gate, re-plan) | [`seqrefactor/orchestrator.py`](seqrefactor/orchestrator.py) (LangGraph) |
| §6 corpus of 28 subjects (26 executable + 2 graph-only cycle fixtures) | [`datasets/synthetic/`](datasets/synthetic/), [`datasets/synthetic/CORPUS.md`](datasets/synthetic/CORPUS.md), generator [`seqrefactor/synth/`](seqrefactor/synth/) |
| §6 statistics (paired one-sided Wilcoxon, rank-biserial r, bootstrap CI, Holm) | [`seqrefactor/eval/stats.py`](seqrefactor/eval/stats.py), [`seqrefactor/eval/h1_safety_check.py`](seqrefactor/eval/h1_safety_check.py) |
| §7.1 Table 4 (per-strategy violations and validity) | [`evaluation/table2_ablation.csv`](evaluation/table2_ablation.csv) (raw reports in `datasets/synthetic/example_run/`); statistics in [`evaluation/H1_SAFETY.md`](evaluation/H1_SAFETY.md) |
| §7.1 open-source module (impact-only: 5 violations, validity 0.583) | [`datasets/opensource/json_java_v1/`](datasets/opensource/json_java_v1/PROVENANCE.md) and its `example_run/` |
| §7.2 RQ2 result | [`evaluation/H1_SAFETY.md`](evaluation/H1_SAFETY.md) (H2), raw runs [`evaluation/phase4_e1_raw_runs.json`](evaluation/phase4_e1_raw_runs.json) |
| §7.2 Table 5 (impact-weight ablation) | [`evaluation/table_impact_ablation.csv`](evaluation/table_impact_ablation.csv) |
| §7.2 quality-weight sensitivity (4 weightings × 2 normalisations) | [`evaluation/table_quality_sensitivity.csv`](evaluation/table_quality_sensitivity.csv) |
| §7.3 Table 6 and RQ3 statistics | [`evaluation/table4_efficiency.csv`](evaluation/table4_efficiency.csv); statistics in [`evaluation/H1_SAFETY.md`](evaluation/H1_SAFETY.md) (H3) |
| §4.3 Table 3 and §7.4 RQ4 (coding-agent harness) | Run in a fork of the public harness of Pietukhin and Polášek ([hpietukhin/refactoring-with-llms](https://github.com/hpietukhin/refactoring-with-llms)), where SEQ-REFACTOR was added as a fourth planner. This repository holds the offline ordering comparison on the same tap4j case ([`evaluation/compare_tap4j_ordering.py`](evaluation/compare_tap4j_ordering.py), [`evaluation/tap4j_ordering_comparison.json`](evaluation/tap4j_ordering_comparison.json)) and the tap4j subject for its own pipeline ([`datasets/opensource/tap4j_4_4_2/`](datasets/opensource/tap4j_4_4_2/PROVENANCE.md)). |

The `tableN_*` file names under `evaluation/` follow the repository's internal numbering, not the
paper's. Use the table above for the mapping.

### Two experimental settings

The paper evaluates SEQ-REFACTOR in two separate settings, and their numbers should not be mixed:

1. **SEQ-REFACTOR's own pipeline (RQ1-RQ3, this repository).** RQ1 and RQ2 use the 28-subject
   controlled corpus. RQ3 compares incremental and from-scratch graph maintenance on the sessions
   recorded in `evaluation/table4_efficiency.csv`, which holds 22 sessions with a non-zero cost
   difference (167 paired steps). Seventeen are corpus sessions (the 15 `synth_*` subjects,
   `pilot_checkout_v1` and `notification_mixed_v1`), recorded on an earlier state of the corpus,
   before the `conflict_*` subjects were added. The other five are synthetic size-sweep sessions
   (`synthetic_V10` to `synthetic_V200`). The 22-session statistics (median speed-up 3.44x,
   p = 4.8×10⁻⁷) are recomputed from this file by `make h1-safety`.
2. **The coding-agent harness (RQ4, a separate experiment).** The public harness of Pietukhin and
   Polášek ([hpietukhin/refactoring-with-llms](https://github.com/hpietukhin/refactoring-with-llms))
   was cloned, and SEQ-REFACTOR was integrated into it as a fourth planner beside DAPS, TopS and
   BeFS. All four planners drove the same LLM agent on one tap4j case, five runs each (paper §4.3,
   Table 3 and §7.4). The harness calls every planner afresh on newly detected smells after each
   edit, so the port rebuilds the dependency graph at every call. That is why RQ4 compares
   orderings, not graph maintenance, and why Table 3 shows a quadratic term for SEQ-REFACTOR that
   the incremental pipeline of setting 1 avoids. The agent runs and their aggregation live in the
   harness fork; this repository keeps only the offline ordering comparison on the same case
   (`evaluation/compare_tap4j_ordering.py`).

### Strategy names

| Paper (§6) | `strategies:` value in configs |
|---|---|
| SEQ-REFACTOR | `seqrefactor` |
| Topology-only | `topo_only` |
| Random-topological | `random_topological` |
| Impact-only | `impact_only` |
| Unordered | `unordered` |
| Random | `random` |
| Search-based (genetic search over feasible schedules) | `search_based` |

`ouni_nsga2` (an NSGA-II multi-objective scheduler) is also implemented and present in
`table2_ablation.csv`, but the paper does not report it.

## How it works

```
S1 DETECT      tree-sitter heuristic detector (or SonarQube adapter) -> SmellInstance[]
S2 BUILD       Table 2 catalogue rules between co-located smells + structural containment
               -> prerequisite edges Ep (hard); signed remove/introduce relations (soft,
               feed only the tie-break Ms)
S3 ORDER       Algorithm 1: max-heap Kahn keyed by (Impact, Ms, id); residual cycles ->
               Tarjan SCCs -> escalated for human review; smells that depend
               on a cycle are held back until it is resolved
S4 RETRIEVE    TF-IDF / embedding retrieval + in-memory call graph -> generation context
S5 GENERATE    deterministic baseline generator | OpenAI LLM adapter, in an isolated copy
S6 VERIFY      metric deltas + JUnit tests (via jvm-sidecar) + architectural checks
S7 GATE        accept -> promote patch, re-detect, incremental graph update, re-plan
               reject -> discard candidate, module untouched
```

Algorithm 1 in brief:

```python
ready = max-heap of {v : indegree(v) == 0}, key (Impact(v), Ms(v), id(v))
while ready:
    v = extract-max(ready); agenda.append(v)
    for successor w of v:
        indegree[w] -= 1
        if indegree[w] == 0: push w onto ready
# vertices never emitted: cycle members -> Tarjan SCCs -> escalate;
# smells that depend on a cycle -> held back (never emitted while it is open)
```

One ordering pass costs `O(|Ep| + |V| log |V|)`. Keeping the graph current costs `Θ(Σ nt²)` edge
derivations if it is rebuilt after every step, and `O(Σ dt)` with incremental maintenance, where
`dt` is the number of vertex pairs the step disturbed (Proposition 2).

SEQ-REFACTOR guarantees **schedule validity** (its agenda respects every supplied edge). It checks
**transformation validity** (each step preserves behaviour) by tests. It assumes **model validity**
(the edges are real), which depends on the hand-authored catalogue.

## Repository layout

```
seqrefactor/                 Python package
  model.py                   pydantic data model shared by every stage
  ingest.py                  module loading (Maven/plain layouts, dependency jars, resources)
  orchestrator.py            LangGraph pipeline, re-plan loop, strategy selection
  cli.py                     `seqrefactor run | order | reproduce | results`
  detect/                    native tree-sitter detector; SonarQube adapter
  graph/                     rules.py (catalogue), builder.py, incremental.py
  order/                     impact.py, orderer.py (Algorithm 1), search_based.py,
                             random_baseline.py, nsga2_scheduler.py
  retrieve/ generate/ verify/  stages S4-S6
  gate.py, report.py         acceptance gate; run reports and hypothesis tests
  synth/                     deterministic generator for the controlled corpus
  eval/                      statistics, table emission and experiment drivers
jvm-sidecar/                 Java 17 / Gradle helper: JUnit execution + CK metrics
datasets/synthetic/          28-subject controlled corpus (+ committed example_run/)
datasets/opensource/         json_java_v1 and tap4j_4_4_2 open-source subjects
evaluation/                  committed results behind the paper (see evaluation/README.md)
configs/                     run configurations (smoke, synthetic, opensource, tap4j, ...)
tests/                       golden, unit, property and integration tests
REPRODUCE.md                 step-by-step regeneration of every reported number
```

## Getting started

Prerequisites: [uv](https://docs.astral.sh/uv/), a **full JDK 17 or newer** (`javac` is needed),
and network access for the first `uv sync` and Gradle build.

```bash
uv sync --group dev                      # Python env from uv.lock
(cd jvm-sidecar && ./gradlew build)      # sidecar jar for real compile/test/metrics
cp .env.example .env                     # optional: only for the LLM generator / SonarQube
uv run pytest -q                         # verify
```

If your default `java` is older than 17, point `JAVA_HOME` at a newer JDK; the sidecar client
uses `JAVA_HOME` before `PATH`.

## Running

```bash
# Read-only: print the agenda and any escalations for one subject
uv run seqrefactor order --config configs/smoke.yaml datasets/synthetic/pilot_checkout_v1

# Full pipeline over a config's subjects x strategies x generators. Each cell runs in its own
# temporary copy, so checked-in datasets are never modified.
uv run seqrefactor run --config configs/synthetic.yaml --out /tmp/seq-runs

# Recompute the paper's H1-H3 statistics from committed data (offline, seconds)
make h1-safety
```

`seqrefactor run` writes one content-hashed `RunReport` JSON per cell plus `summary.json`.
`seqrefactor reproduce <report.json>` recomputes the derived measures from a stored report and
checks that they match. Code that calls `Orchestrator.run_one()` directly still modifies the path
it is given, so use a scratch copy there.

## Testing

```bash
uv run pytest -q                 # 172 tests
uv run pytest tests/golden -q    # Algorithm 1 never places a smell before an open prerequisite
uv run pytest tests/property -q  # incremental maintenance == from-scratch rebuild, step by step
uv run pytest tests/integration -q  # full pipeline with the real sidecar
```

Tests that need the built sidecar skip themselves with a clear reason if the jar is missing.

## Datasets

**Controlled corpus (`datasets/synthetic/`, 28 subjects).** Every subject's `manifest.yaml`
declares its ground-truth prerequisite structure, which defines the violations RQ1 counts.

| Family | Subjects | Purpose |
|---|---|---|
| Conflict benchmark | 10 `conflict_*` (pairs, widths 2/4/6, chains of depth 2-5) | A low-impact prerequisite precedes a higher-impact dependent, so impact order and dependency order conflict by construction |
| Generated grid | 15 `synth_*` (small/medium/large/xlarge; low/medium/high density; cycle and signed variants) | Size and density variation, with severity decorrelated from dependency role |
| Hand-written | `pilot_checkout_v1` | Compiled, tested God Class module (the illustrative pilot) |
| Graph-only cycle fixtures | `billing_cycle_v1`, `notification_mixed_v1` | Full and partial SCC escalation (no Java source) |

`datasets/synthetic/CORPUS.md` lists every generated subject and its seed; the corpus regenerates
byte for byte from the master seed (REPRODUCE.md §3).

**Open-source subjects (`datasets/opensource/`).** These have no hand-declared ground truth, so
they serve as feasibility checks, not benchmarks.

- [`json_java_v1`](datasets/opensource/json_java_v1/PROVENANCE.md): a filtered copy of
  stleary/JSON-java at a pinned commit (26 classes, 126 detected smells). In a 12-step ablation
  run, impact-only committed 5 cascading violations (validity 0.583), while SEQ-REFACTOR,
  topology-only and unordered committed none. This is the open-source module of paper §7.1.
- [`tap4j_4_4_2`](datasets/opensource/tap4j_4_4_2/PROVENANCE.md): the tap4j core module at
  `936a0d1` (40 production and 64 test classes, all 160 tests pass through the sidecar). Run
  `mvn dependency:copy-dependencies` first, as its PROVENANCE describes. The RQ4 harness case is
  a different snapshot of tap4j (three classes, 17 Organic smells), handled in the harness fork.

## Supplementary material not reported in the paper

These artefacts come from development experiments. They are kept because the code that produces
them is still part of the package, but the paper does not rely on them:

- `evaluation/table3_depmass.*`: dependency-mass study (internal "H4"; not supported, p = 0.486).
  In the paper the signed mass serves only as a tie-break.
- `evaluation/table5_detector_quality.*`: detector precision/recall against planted smells.
- `evaluation/table6_random_baseline.*`: random-order reference statistics.
- `evaluation/table4_efficiency_current_corpus.*`, `evaluation/RQ3_CURRENT_CORPUS.md`: RQ3
  repeated on the current 28-subject corpus (`make rq3-current`). Incremental maintenance is still
  significantly cheaper (p ≈ 0.001), but the median session speed-up is about 2x, not 3.44x: the
  one-step `conflict_*` subjects and the pilot are slightly slower incrementally, while every
  multi-step subject speeds up and the gain grows with size.
- `evaluation/fig_scaling.*`, `evaluation/scaling_summary.md`: log-log scaling plot of
  per-step edge derivations.
- `evaluation/llm_pilot/`, `evaluation/llm_eval_modest/`: small LLM-generator runs.
- `evaluation/SUMMARY.md`: summary emitted by `seqrefactor results`, using the repository's
  internal H1-H4 labels.
- The `ouni_nsga2` strategy.

## Scope and limitations

- The study evaluates how smell fixes are ordered, not how well an LLM refactors. The 28-subject
  experiments use a deterministic generator, which isolates the effect of the order but makes
  net smell resolution generator-dependent, so that quantity is not an outcome.
- The prerequisite catalogue (Table 2) is hand-authored. SEQ-REFACTOR guarantees that its
  schedules respect the edges it is given, not that the rules capture every real dependency.
- Behaviour preservation is checked by tests, not proved.
- RQ4 is exploratory: one case, five runs per planner, and the case produced no prerequisite
  edges.
- The SonarQube adapter is implemented against the documented Web API but has not been verified
  against a live server.

## Configuration and secrets

`.env` (gitignored) configures optional integrations. Copy `.env.example` to start.

| Variable | Used by | If unset |
|---|---|---|
| `OPENAI_API_KEY` | LLM generator, embedding retrieval | LLM generator only replays cached responses; retrieval falls back to TF-IDF |
| `SEQREFACTOR_LLM_MODEL` | LLM generator | `gpt-4.1-mini` |
| `SEQREFACTOR_SEED` | seeding | `20260101` |
| `SONARQUBE_URL`, `SONARQUBE_TOKEN` | `detect/sonar.py` | native detector is used |

## License

MIT, as declared in `pyproject.toml`. No separate `LICENSE` file is included yet. Third-party
subjects under `datasets/opensource/` keep their own licences (see each `PROVENANCE.md`).
