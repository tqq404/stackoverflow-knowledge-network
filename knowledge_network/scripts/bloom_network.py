"""Step 5: split the answer network by Bloom's level and compare answerers.

    python -m knowledge_network.scripts.bloom_network

Needs the network step (for the drawn nodes and their positions) and the classify step.
Writes:
- results/figures/bloom_network_multiedge.png   one edge per (pair, level), all levels together
- results/figures/bloom_network_by_level.png    one panel per level, same node positions
- results/figures/bloom_answerer_profiles.png   level mix of the 15 top answerers
- results/tables/bloom_display_edges.csv        every drawn (answerer, asker, level) edge
- results/tables/bloom_level_edges.csv          per level: edges, questions, answerers, askers (full graph)
- results/tables/bloom_answerer_profiles.csv    level shares, mean level, higher-order share
- results/tables/bloom_top_vs_rest.md           top 15 answerers vs the rest, with tests
"""

from __future__ import annotations

import json

import pandas as pd

from knowledge_network.services.bloom_graph import (answerer_profiles, top_vs_rest,
                                                    answers_with_levels, build_bloom_multigraph,
                                                    level_edge_summary, level_subgraph,
                                                    overall_mean_level)
from knowledge_network.services.cleaning import load_tables
from knowledge_network.services.graph import build_graph
from knowledge_network.services.plotting import (draw_answerer_profiles, draw_bloom_multiedge,
                                                 draw_bloom_small_multiples)
from knowledge_network.settings import get_settings


def main() -> None:
    settings = get_settings()
    layout_path = settings.results_dir / "display_layout.json"
    for needed, step in ((layout_path, "network"), (settings.bloom_csv, "classify")):
        if not needed.exists():
            raise SystemExit(f"{needed} not found: run the {step} step first.")
    _, answers, users = load_tables(settings.questions_csv, settings.answers_csv,
                                    settings.users_csv)
    bloom = pd.read_csv(settings.bloom_csv)
    graph = build_graph(answers, users)
    levels = answers_with_levels(answers, bloom)
    multi = build_bloom_multigraph(levels, graph)

    saved = json.loads(layout_path.read_text(encoding="utf-8"))
    nodes = [int(n) for n in saved["nodes"]]
    pos = {int(n): tuple(xy) for n, xy in saved["positions"].items()}
    shown = level_subgraph(multi, nodes)

    names = {n: graph.nodes[n].get("name", str(n)) for n in nodes}
    edges = pd.DataFrame([{"answerer": names[u], "asker": names[v], "level": k,
                           "questions": d["weight"]}
                          for u, v, k, d in shown.edges(keys=True, data=True)])
    edges.to_csv(settings.tables_dir / "bloom_display_edges.csv", index=False)
    level_edge_summary(multi).to_csv(settings.tables_dir / "bloom_level_edges.csv", index=False)

    pairs = shown.to_undirected(as_view=False)
    draw_bloom_multiedge(
        shown, pos, settings.figures_dir / "bloom_network_multiedge.png",
        f"The same {len(nodes)} users, one edge per Bloom's level",
        f"{shown.number_of_edges()} level edges between {len(set(map(frozenset, pairs.edges())))} "
        "answerer-asker pairs. Width = questions answered at that level.")
    draw_bloom_small_multiples(shown, pos, settings.figures_dir / "bloom_network_by_level.png",
                               f"Who answers which Bloom's level (same {len(nodes)} users, same positions)")

    profiles = answerer_profiles(levels, users, top_n=15)
    profiles.to_csv(settings.tables_dir / "bloom_answerer_profiles.csv", index=False)
    shares = profiles.set_index("display_name")
    draw_answerer_profiles(shares, settings.figures_dir / "bloom_answerer_profiles.png",
                           "Bloom's level mix of the questions each top answerer answered")
    comparison = top_vs_rest(levels, users, top_n=15)
    lines = ["| Statistic | Value |", "|---|---:|"] + [
        f"| {k.replace('_', ' ')} | {v:.4g} |" if isinstance(v, float) else
        f"| {k.replace('_', ' ')} | {v:,} |" for k, v in comparison.items()]
    (settings.tables_dir / "bloom_top_vs_rest.md").write_text(
        "# 15 top answerers vs everyone else (levels: 1 = Remembering ... 6 = Creating)\n\n"
        + "\n".join(lines) + "\n", encoding="utf-8")
    print(edges.to_string(index=False))
    print("\n".join(lines))
    print()
    print(profiles[["display_name", "answers", "mean_level", "higher_order_share"]].round(2)
          .to_string(index=False))
    print(f"\nAll answered questions: mean level {overall_mean_level(levels):.2f} "
          f"(1 = Remembering ... 6 = Creating; each answer counts once).")


if __name__ == "__main__":
    main()
