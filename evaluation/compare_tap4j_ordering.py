"""Compare native SEQ and Havriil planner orders on one shared Tap4j baseline.

Run this with Havriil's Python environment. No refactoring agent or LLM call is
made; ORGANIC findings and the Spoon AST index are computed from the same commit.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any

SEQ_ROOT = Path(__file__).resolve().parents[1]
CASE_ID = "Tap4j:462ab4c8c308"
START_COMMIT = "fb2451c64b4d78d1db062eac6695dab2fe1af2a2"
TARGET_ELEMENTS = [
    "org.tap4j.consumer.TestTap13Consumer",
    "org.tap4j.model.BailOut",
    "org.tap4j.producer.TestTap13YamlProducer",
]
SEQ_CATEGORIES = {
    "Feature Envy": "FeatureEnvy",
    "Long Method": "LongMethod",
    "Message Chains": "MessageChains",
}


def pairwise_agreement(first: list[str], second: list[str]) -> dict[str, Any]:
    first_positions = {item: index for index, item in enumerate(first)}
    second_positions = {item: index for index, item in enumerate(second)}
    concordant = 0
    discordant = 0
    for index, left in enumerate(first):
        for right in first[index + 1 :]:
            same_direction = (first_positions[left] < first_positions[right]) == (
                second_positions[left] < second_positions[right]
            )
            if same_direction:
                concordant += 1
            else:
                discordant += 1
    pair_count = concordant + discordant
    rank_differences = [
        abs(first_positions[item] - second_positions[item])
        for item in first_positions.keys() & second_positions.keys()
    ]
    return {
        "items": len(set(first) & set(second)),
        "pairs": pair_count,
        "concordant": concordant,
        "discordant": discordant,
        "kendall_tau": (concordant - discordant) / pair_count if pair_count else None,
        "agreement_fraction": concordant / pair_count if pair_count else None,
        "mean_absolute_rank_displacement": (
            sum(rank_differences) / len(rank_differences) if rank_differences else None
        ),
        "max_absolute_rank_displacement": max(rank_differences, default=None),
    }


def edge_violations(order: list[str], graph: Any) -> list[dict[str, str]]:
    positions = {item: index for index, item in enumerate(order)}
    return [
        {"source": source, "target": target, "kind": data["kind"]}
        for source, target, data in graph.edges(data=True)
        if positions[source] >= positions[target]
    ]

def preference_order_audit(order: list[str], graph: Any, nx: Any) -> dict[str, Any]:
    condensation = nx.condensation(graph)
    component_by_smell = {
        smell_id: component_id
        for component_id, data in condensation.nodes(data=True)
        for smell_id in data["members"]
    }
    positions = {item: index for index, item in enumerate(order)}
    within_cycle_violations = 0
    cross_component_violations = 0
    cross_component_edges = 0
    violated_edges = 0
    for source, target in graph.edges:
        violated = positions[source] >= positions[target]
        violated_edges += int(violated)
        if component_by_smell[source] == component_by_smell[target]:
            within_cycle_violations += int(violated)
        else:
            cross_component_edges += 1
            cross_component_violations += int(violated)
    return {
        "preference_edges": graph.number_of_edges(),
        "violated_edges": violated_edges,
        "within_scc_violations": within_cycle_violations,
        "cross_scc_edges": cross_component_edges,
        "cross_scc_violations": cross_component_violations,
        "cyclic_components": sum(
            len(data["members"]) > 1 for _, data in condensation.nodes(data=True)
        ),
        "largest_scc": max(
            (len(data["members"]) for _, data in condensation.nodes(data=True)),
            default=0,
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--havriil-root", type=Path, required=True)
    parser.add_argument("--tap4j-root", type=Path, required=True)
    parser.add_argument("--ast-index", type=Path, default=None)
    parser.add_argument(
        "--output",
        type=Path,
        default=SEQ_ROOT / "evaluation" / "tap4j_ordering_comparison.json",
    )
    args = parser.parse_args()
    havriil_root = args.havriil_root.resolve()
    tap4j_root = args.tap4j_root.resolve()
    sys.path.insert(0, str(SEQ_ROOT))
    sys.path.insert(0, str(havriil_root))

    add_opens = "--add-opens=java.base/java.util=ALL-UNNAMED"
    java_options = os.environ.get("JAVA_TOOL_OPTIONS", "").split()
    if add_opens not in java_options:
        os.environ["JAVA_TOOL_OPTIONS"] = " ".join([*java_options, add_opens]).strip()

    import networkx as nx
    from detection.organic import OrganicDetector
    from planning.ast.models import AstIndex
    from planning.ast.relations import AstRelations
    from planning.ast.runner import GradleRunner
    from planning.greedy import GreedyPlanner
    from planning.organic_rules import organic_rules
    from planning.state import state_from_smells
    from planning.topo import (
        distance_score,
        positive_distance_edges,
        preference_graph,
        topological_smell_order,
        vertex_score,
        vertex_weights,
    )
    from repository.repo import Repo
    from workflows.composite.nodes.detect import filter_smells_to_elements

    from seqrefactor import ingest
    from seqrefactor.graph.builder import build as build_seq_graph
    from seqrefactor.model import ImpactWeights, SmellInstance
    from seqrefactor.order.impact import score as score_impact
    from seqrefactor.order.orderer import order as seq_order
    from seqrefactor.verify.metrics import snapshot as metric_snapshot

    if args.ast_index is None:
        ast_index = GradleRunner(Repo(tap4j_root)).inspect()
    else:
        ast_index = AstIndex.model_validate_json(
            args.ast_index.read_text(encoding="utf-8")
        )
    relations = AstRelations.from_index(ast_index)
    all_feedback = OrganicDetector().detect_feedback(
        tap4j_root,
        commit_hash=START_COMMIT,
    )
    selected_smells = set(
        filter_smells_to_elements(
            [entry.smell for entry in all_feedback],
            TARGET_ELEMENTS,
        )
    )
    feedback = [entry for entry in all_feedback if entry.smell in selected_smells]
    if len(feedback) != 17:
        raise RuntimeError(f"Expected 17 baseline findings for {CASE_ID}, got {len(feedback)}")

    havriil_state = state_from_smells(
        [entry.smell for entry in feedback],
        ast_index,
        tap4j_root,
    )
    feedback_by_id = {entry.smell.id: entry for entry in feedback}
    havriil_graph = preference_graph(havriil_state, organic_rules, relations)
    havriil_topo = topological_smell_order(havriil_state, organic_rules, relations)
    havriil_topo_ids = [item.id for item in havriil_topo]

    greedy_planner = GreedyPlanner(ast_index=ast_index)
    remaining_smells = [entry.smell for entry in feedback]
    havriil_greedy_ids: list[str] = []
    while remaining_smells:
        selected = greedy_planner.plan_next_smell(remaining_smells, tap4j_root)
        if selected is None:
            break
        havriil_greedy_ids.append(selected.id)
        remaining_smells = [smell for smell in remaining_smells if smell.id != selected.id]

    seq_nodes = [
        SmellInstance(
            id=entry.smell.id,
            category=SEQ_CATEGORIES[entry.smell.type],
            loc=[entry.owner],
            severity=float(entry.smell.severity_score),
        )
        for entry in feedback
    ]
    seq_graph = build_seq_graph(seq_nodes)
    seq_impact = score_impact(seq_graph, ImpactWeights())
    seq_ordering = seq_order(seq_graph, seq_impact)
    seq_ids = seq_ordering.agenda

    metric_data = metric_snapshot(ingest.load(tap4j_root))
    class_names = set(metric_data.ck_by_class)

    def class_for(location: str) -> str | None:
        if location in class_names:
            return location
        candidate = location.rsplit(".", maxsplit=1)[0]
        return candidate if candidate in class_names else None

    def measured_coupling(locations: list[str]) -> float:
        values = [
            metric_data.ck_by_class[class_name]["cbo"]
            for location in locations
            if (class_name := class_for(location))
        ]
        return sum(values) / len(values) if values else 0.0

    def measured_complexity(locations: list[str]) -> float:
        values: list[float] = []
        for location in locations:
            method = metric_data.methods_by_qualified_name.get(location)
            if method is not None:
                values.append(float(method.cyclomatic_complexity))
                continue
            class_name = class_for(location)
            if class_name is not None:
                values.extend(
                    float(method.cyclomatic_complexity)
                    for method in metric_data.methods_by_qualified_name.values()
                    if method.qualified_name.startswith(class_name + ".")
                )
        return sum(values) / len(values) if values else 0.0

    class MetricBackedProvider:
        def coupling(self, locations: list[str]) -> float:
            return measured_coupling(locations)

        def complexity(self, locations: list[str]) -> float:
            return measured_complexity(locations)

    seq_measured_impact = score_impact(
        seq_graph,
        ImpactWeights(),
        metrics=MetricBackedProvider(),
    )
    seq_measured_ordering = seq_order(seq_graph, seq_measured_impact)
    seq_measured_ids = seq_measured_ordering.agenda

    labels = {
        key: {
            "type": value.smell.type,
            "owner": value.owner,
            "line": value.smell.location.range.start.line + 1,
        }
        for key, value in feedback_by_id.items()
    }
    seq_positions = {item: index for index, item in enumerate(seq_ids)}
    seq_prerequisites = [
        (edge.src, edge.dst)
        for edge in seq_graph.edges
        if edge.polarity == "prerequisite"
    ]
    preference_weights = vertex_weights(havriil_graph)
    preference_edges = positive_distance_edges(havriil_graph)
    result = {
        "benchmark": {
            "case_id": CASE_ID,
            "start_commit": START_COMMIT,
            "target_elements": TARGET_ELEMENTS,
            "finding_count": len(feedback),
            "finding_types": dict(Counter(item.smell.type for item in feedback)),
            "ast_elements": len(ast_index.elements),
            "ast_edges": len(ast_index.edges),
            "unresolved_calls": ast_index.unresolved_calls,
        },
        "seqrefactor_primary": {
            "algorithm": "priority-queue Kahn; impact among prerequisite-ready nodes",
            "impact_provider": "SeverityMetricProvider fallback used by the CLI",
            "agenda": [
                {"id": key, **labels[key], "impact": seq_impact[key]}
                for key in seq_ids
            ],
            "graph_edges": len(seq_graph.edges),
            "prerequisite_edges": len(seq_prerequisites),
            "prerequisite_violations": sum(
                seq_positions[source] >= seq_positions[target]
                for source, target in seq_prerequisites
            ),
            "impact_reciprocal_rank_score": sum(
                seq_impact[key] / (rank + 1) for rank, key in enumerate(seq_ids)
            ),
            "operation_counters": seq_ordering.counters.model_dump(),
        },
        "seqrefactor_metric_sensitivity": {
            "algorithm": "same SEQ primary ordering with measured CBO + tree-sitter cyclomatic complexity",
            "note": "Sensitivity only; not the current CLI fallback provider.",
            "agenda": [
                {"id": key, **labels[key], "impact": seq_measured_impact[key]}
                for key in seq_measured_ids
            ],
            "impact_reciprocal_rank_score": sum(
                seq_measured_impact[key] / (rank + 1)
                for rank, key in enumerate(seq_measured_ids)
            ),
            "operation_counters": seq_measured_ordering.counters.model_dump(),
        },
        "havriil_tops": {
            "algorithm": "SCC-condensed topological orders; normalized distance + vertex score",
            "agenda": [
                {"id": key, **labels[key], "vertex_weight": preference_weights[key]}
                for key in havriil_topo_ids
            ],
            "preference_edges": havriil_graph.number_of_edges(),
            "edge_kinds": dict(
                Counter(data["kind"] for _, _, data in havriil_graph.edges(data=True))
            ),
            "preference_audit": preference_order_audit(havriil_topo_ids, havriil_graph, nx),
            "positive_distance_score": distance_score(havriil_topo_ids, preference_edges),
            "vertex_score": vertex_score(havriil_topo_ids, preference_weights),
        },
        "havriil_default_greedy": {
            "algorithm": "iterative max positive-side-effect count; negative effects ignored",
            "agenda": [
                {"id": key, **labels[key], "positive_score": preference_weights[key]}
                for key in havriil_greedy_ids
            ],
            "preference_audit": preference_order_audit(havriil_greedy_ids, havriil_graph, nx),
        },
        "pairwise_agreement": {
            "seqrefactor_vs_havriil_tops": pairwise_agreement(seq_ids, havriil_topo_ids),
            "seqrefactor_metric_sensitivity_vs_havriil_tops": pairwise_agreement(
                seq_measured_ids,
                havriil_topo_ids,
            ),
            "seqrefactor_vs_havriil_default_greedy": pairwise_agreement(
                seq_ids,
                havriil_greedy_ids,
            ),
            "havriil_tops_vs_havriil_default_greedy": pairwise_agreement(
                havriil_topo_ids,
                havriil_greedy_ids,
            ),
        },
    }
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "benchmark": result["benchmark"]}, indent=2))


if __name__ == "__main__":
    main()