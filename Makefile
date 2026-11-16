CONFIG ?= configs/ablation.yaml
OUT ?= results

.PHONY: results test scaling h1-safety rq3-current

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

# Supplementary: repeat the RQ3 corpus measurement on the current 28-subject
# corpus into evaluation/table4_efficiency_current_corpus.* and
# evaluation/RQ3_CURRENT_CORPUS.md. Offline, a few seconds. Does not modify
# evaluation/table4_efficiency.csv (the data behind the paper's RQ3).
rq3-current:
	uv run python -m seqrefactor.eval.rq3_current_corpus
