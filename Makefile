CONFIG ?= configs/ablation.yaml
OUT ?= results

.PHONY: results test scaling h1-safety

# Run the ablation matrix for $(CONFIG) and write table2/3/4 + SUMMARY.md to
# $(OUT) (internal table numbering; see README.md for the paper mapping).
# The ablation needs the built jvm-sidecar and is skipped with a clear message
# if it isn't present. For the paper's 28-subject corpus use
# CONFIG=configs/synthetic.yaml (see REPRODUCE.md section 3).
results:
	uv run seqrefactor results --config $(CONFIG) --out $(OUT)

test:
	uv run pytest -q

# Regenerate the supplementary scaling plot (evaluation/fig_scaling.*) and
# scaling_summary.md from the committed evaluation/table4_efficiency.csv.
# Does NOT re-run the scaling study itself -- see REPRODUCE.md section 5.
scaling:
	uv run python -m seqrefactor.eval.plot_scaling

# Recompute the paper's H1-H3 statistics (RQ1-RQ3) and the Holm adjustment
# into evaluation/H1_SAFETY.md and evaluation/table_h1_safety.csv. Fully
# offline; reads only committed CSV/JSON, runs no new experiments.
h1-safety:
	uv run python -m seqrefactor.eval.h1_safety_check
