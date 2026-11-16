# SEQ-REFACTOR results summary

Read this before updating any paper claim with a number from `results/`.

| Hypothesis | Supported | n | p-value | effect size (r) | note |
| --- | --- | --- | --- | --- | --- |
| H1_fewer_cascading_violations_vs_unordered | yes | 28 | 0.04163 | 1 | supported at p<0.05 (H_alt: greater) |
| H2_higher_nsr_vs_unordered | insufficient data | 28 | n/a | n/a | every paired difference is exactly zero; the test is degenerate. |
| H2_higher_nsr_vs_topo_only | insufficient data | 28 | n/a | n/a | every paired difference is exactly zero; the test is degenerate. |
| H3_higher_auc_vs_topo_only | yes | 28 | 0.0009208 | 0.978 | supported at p<0.05 (H_alt: greater) |
| H4_dependency_mass | no | 28 | 0.4861 | 0.01099 | not supported at p<0.05 (H_alt: greater) |

H5 (incremental maintenance is bit-for-bit identical to a from-scratch rebuild) is not a statistical hypothesis: it is guaranteed by construction (see `seqrefactor/graph/incremental.py`'s design note) and enforced by `tests/property/test_incremental_equivalence.py`, which must pass for any number in `table4_efficiency` to be trustworthy.

HONESTY NOTE: H4's dependency-mass inputs are seeded catalogue defaults (`seqrefactor/graph/rules.py`), not mined from version history -- see that module's docstring. The dependency mass is used only as a tie-break in the paper (Ms in Algorithm 1), and H4 is not one of the paper's hypotheses. Labels H1-H4 here are this repository's internal names; see `evaluation/H1_SAFETY.md` for the paper's H1-H3.
