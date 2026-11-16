# tap4j 4.4.2 core subject

## Source and scope

- Upstream: <https://github.com/tupilabs/tap4j>
- Pinned tag: `tap4j-parent-4.4.2`
- Commit: `936a0d162cf9460a0c0eba56e9965bdec64c6d1d`
- License: MIT; upstream `LICENSE` is retained in this snapshot.
- Analyzed module: `tap4j/` only. The upstream `tap4j-ext` and Perl integration modules
  are not part of this SEQ-Refactor subject.
- Source/test layout: Maven `src/main/java` and `src/test/java`; Java 8 source target,
  JUnit 4 tests, and SnakeYAML 1.17 as the runtime dependency.

## Reproduce the pinned source

From the SEQ-Refactor repository root:

```bash
git clone https://github.com/tupilabs/tap4j.git /tmp/tap4j-upstream
git -C /tmp/tap4j-upstream checkout 936a0d162cf9460a0c0eba56e9965bdec64c6d1d
```

This directory is the `git archive` snapshot of that commit. The resolved runtime jar is
generated rather than committed:

```bash
mvn -B -f datasets/opensource/tap4j_4_4_2/tap4j/pom.xml dependency:copy-dependencies \
  -DincludeScope=runtime
```

The Maven command places SnakeYAML under `tap4j/target/dependency/`, which ingestion discovers
and passes to the sidecar. Standard `src/main/resources` and `src/test/resources` roots are also
added to the sidecar classpath.

## Validation and use

Validated with JDK 21 and Maven 3.9.12: the pinned core module's own Maven test run passed, and
SEQ-Refactor's sidecar compiled the module and ran all 160 discovered JUnit 4 tests successfully
(40 production Java files, 64 test Java files, 48 resource files). The native detector found 19
smells. These are exploratory detector results, not manually labeled ground truth.

The subject has no hand-declared prerequisite graph or mined reference order, so it is suitable
for the open-source ablation tier only, not the ordering golden test or dependency-mass study.
`configs/tap4j.yaml` caps each strategy at six steps. The CLI matrix runner evaluates each cell in
its own temporary copy, preserving this checked-in snapshot. Setup and run commands:

```bash
mvn -B -f datasets/opensource/tap4j_4_4_2/tap4j/pom.xml dependency:copy-dependencies \
  -DincludeScope=runtime
uv run seqrefactor run --config configs/tap4j.yaml --out /tmp/seqrefactor-tap4j-results-isolated
```

The preserved `example_run/summary.json` records this six-step-per-arm run: `seqrefactor`,
`topo_only`, and `unordered` each had 0 cascading violations; `impact_only` had 6. All four had
zero net smell resolution. The baseline generator repeatedly wraps the same method and introduces
another detected smell, so this is evidence that the full pipeline runs, not evidence of effective
refactoring. With one subject, the configured paired hypothesis tests correctly report insufficient
sample size.