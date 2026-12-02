"""Step 3: build the answer network, compute the measures and draw the ~20-node graph.

    python -m knowledge_network.scripts.network

Writes:
- results/figures/network_top20.png
- results/tables/graph_summary.md            full-graph statistics
- results/tables/display_nodes_measures.csv  measures for the drawn nodes (computed on the full graph)
- results/tables/display_nodes_measures.md   the same as a Markdown table
- results/tables/top_hubs.csv, top_authorities.csv   top 10 of the full graph
- results/tables/all_user_measures.csv       every user
- results/display_layout.json                drawn nodes and their positions (reused by Bloom's figures)
"""

from __future__ import annotations

import json

import pandas as pd

from knowledge_network.services.cleaning import load_tables
from knowledge_network.services.graph import (build_graph, display_subgraph, graph_summary,
                                              select_display_nodes)
from knowledge_network.services.metrics import node_measures, role
from knowledge_network.services.plotting import draw_network, layout
from knowledge_network.settings import get_settings

MEASURE_COLUMNS = ["user_id", "display_name", "role", "questions_asked", "answers_given",
                   "activity", "in_degree", "out_degree", "in_degree_centrality",
                   "out_degree_centrality", "hub", "authority", "in_degree_centrality_rank",
                   "out_degree_centrality_rank", "hub_rank", "authority_rank",
                   "in_largest_component", "in_hits_block"]


def fmt(value: float) -> str:
    """Scientific notation for tiny values so they don't print as 0.000000."""
    if value == 0:
        return "0"
    return f"{value:.2e}" if abs(value) < 1e-3 else f"{value:.4f}"


def rank(value) -> str:
    return "—" if pd.isna(value) else f"{int(value):,}"


def markdown_table(table) -> str:
    header = ("| User | Role | Asked | Answered | In-deg. | Out-deg. | In-degree centrality "
              "| Out-degree centrality | Hub (rank) | Authority (rank) |")
    lines = [header, "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in table.itertuples(index=False):
        lines.append(
            f"| {r.display_name} | {r.role} | {r.questions_asked} | {r.answers_given} | "
            f"{r.in_degree} | {r.out_degree} | {fmt(r.in_degree_centrality)} | "
            f"{fmt(r.out_degree_centrality)} | {fmt(r.hub)} ({rank(r.hub_rank)}) | "
            f"{fmt(r.authority)} ({rank(r.authority_rank)}) |")
    return "\n".join(lines)


def main() -> None:
    settings = get_settings()
    settings.ensure_dirs()
    questions, answers, users = load_tables(settings.questions_csv, settings.answers_csv,
                                            settings.users_csv)
    graph = build_graph(answers, users)
    summary = graph_summary(graph)

    top_active = list(users["user_id"][: settings.display_nodes])
    summary["edges_among_20_most_active_users"] = display_subgraph(graph, top_active).number_of_edges()

    measures = node_measures(graph)
    measures["role"] = measures.apply(role, axis=1)
    summary["hits_block_hubs"] = int((measures["hub"] > 0).sum())
    summary["hits_block_authorities"] = int((measures["authority"] > 0).sum())
    measures[MEASURE_COLUMNS].to_csv(settings.tables_dir / "all_user_measures.csv", index=False)
    measures.sort_values("hub", ascending=False).head(10)[MEASURE_COLUMNS].to_csv(
        settings.tables_dir / "top_hubs.csv", index=False)
    measures.sort_values("authority", ascending=False).head(10)[MEASURE_COLUMNS].to_csv(
        settings.tables_dir / "top_authorities.csv", index=False)

    n_answerers = 6
    nodes = select_display_nodes(graph, settings.display_nodes, n_answerers=n_answerers)
    display = display_subgraph(graph, nodes)
    shown = measures.set_index("user_id").loc[nodes].reset_index()
    shown = shown.sort_values(["answers_given", "questions_asked"], ascending=False)
    shown[MEASURE_COLUMNS].to_csv(settings.tables_dir / "display_nodes_measures.csv", index=False)
    (settings.tables_dir / "display_nodes_measures.md").write_text(
        "# Measures for the drawn nodes (computed on the full graph)\n\n"
        f"Ranks are among the {graph.number_of_nodes():,} users (1 = highest; tied users share "
        "the best rank). A score of 0 has no rank (—). HITS gives all its score to one block "
        f"of the network: {summary['hits_block_hubs']:,} answerers linked through askers they "
        f"share and {summary['hits_block_authorities']:,} askers linked through shared "
        "answerers. Everyone else scores 0.\n\n" + markdown_table(shown) + "\n",
        encoding="utf-8")

    summary["display_nodes"] = display.number_of_nodes()
    summary["display_edges"] = display.number_of_edges()
    summary["display_edge_weight"] = int(display.size(weight="weight"))
    lines = ["# Full graph summary", "", "| Statistic | Value |", "|---|---:|"]
    lines += [f"| {k.replace('_', ' ')} | {v:.3g} |" if isinstance(v, float)
              else f"| {k.replace('_', ' ')} | {v:,} |" for k, v in summary.items()]
    (settings.tables_dir / "graph_summary.md").write_text("\n".join(lines) + "\n",
                                                          encoding="utf-8")

    pos = layout(display, settings.seed)
    (settings.results_dir / "display_layout.json").write_text(json.dumps(
        {"nodes": nodes, "positions": {str(n): [float(x), float(y)] for n, (x, y) in pos.items()}},
        indent=1), encoding="utf-8")
    draw_network(
        display, pos, settings.figures_dir / "network_top20.png",
        f"Who answers whom in [{settings.tag}], {settings.from_date:%Y}-{settings.to_date:%Y}",
        f"{display.number_of_nodes()} users: the {n_answerers} top answerers and the askers "
        f"they answered "
        f"most. Arrow = answerer to asker.")

    print("\n".join(lines))
    print(f"\nDrawn: {display.number_of_nodes()} nodes, {display.number_of_edges()} edges. "
          f"Tables in {settings.tables_dir}, figure in {settings.figures_dir}.")


if __name__ == "__main__":
    main()
