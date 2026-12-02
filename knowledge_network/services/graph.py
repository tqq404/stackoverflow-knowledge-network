"""Build the answer network and pick the ~20 nodes we draw.

Nodes are users. A directed edge u -> v means u answered at least one of v's questions; its
`weight` is how many of v's questions u answered. After cleaning, each (answerer, question) pair
appears once, so counting answers counts questions.

Node attribute `activity` = questions asked + answers given (in the cleaned data). It sets the
drawn node size.
"""

from __future__ import annotations

import networkx as nx
import pandas as pd


def build_graph(answers: pd.DataFrame, users: pd.DataFrame) -> nx.DiGraph:
    graph = nx.DiGraph()
    for row in users.itertuples(index=False):
        graph.add_node(int(row.user_id), name=str(row.display_name),
                       questions_asked=int(row.questions_asked),
                       answers_given=int(row.answers_given), activity=int(row.activity))
    pairs = answers.groupby(["answerer_id", "asker_id"]).size()
    for (answerer, asker), count in pairs.items():
        graph.add_edge(int(answerer), int(asker), weight=int(count))
    return graph


def select_display_nodes(graph: nx.DiGraph, n_nodes: int = 20,
                         n_answerers: int = 6) -> list[int]:
    """Top answerers plus the askers they answer most, about `n_nodes` in all.

    Why not just the 20 most active users? In this tag they barely touch: the most active users
    are answerers, and answerers rarely answer each other, so that graph has almost no edges.

    1. Take the `n_answerers` users with the most answers given (ties: more activity, lower id).
    2. Give each of them their most-answered asker, so every answerer has a visible edge.
    3. Fill the remaining places with the askers who received the most answers from the chosen
       answerers in total (ties: more activity, lower id).
    """
    if n_nodes <= 0:
        return []
    n_answerers = max(1, min(n_answerers, n_nodes))

    def key(node: int) -> tuple:
        attrs = graph.nodes[node]
        return (-attrs.get("answers_given", 0), -attrs.get("activity", 0), node)

    answerers = sorted((n for n in graph if graph.out_degree(n) > 0), key=key)[:n_answerers]
    chosen: list[int] = list(answerers)
    chosen_set = set(chosen)

    for answerer in answerers:
        if len(chosen) >= n_nodes:
            break
        targets = sorted(((d["weight"], v) for _, v, d in graph.out_edges(answerer, data=True)
                          if v not in chosen_set),
                         key=lambda t: (-t[0], -graph.nodes[t[1]].get("activity", 0), t[1]))
        if targets:
            chosen.append(targets[0][1])
            chosen_set.add(targets[0][1])

    received: dict[int, int] = {}
    for answerer in answerers:
        for _, asker, data in graph.out_edges(answerer, data=True):
            if asker not in chosen_set:
                received[asker] = received.get(asker, 0) + data["weight"]
    ranked = sorted(received, key=lambda v: (-received[v], -graph.nodes[v].get("activity", 0), v))
    for asker in ranked:
        if len(chosen) >= n_nodes:
            break
        chosen.append(asker)
    return chosen


def display_subgraph(graph: nx.DiGraph, nodes: list[int]) -> nx.DiGraph:
    """The induced subgraph on `nodes`, as a copy (edges among the chosen users only)."""
    return graph.subgraph(nodes).copy()


def graph_summary(graph: nx.DiGraph) -> dict:
    weights = [d["weight"] for _, _, d in graph.edges(data=True)]
    answerers = sum(1 for n in graph if graph.out_degree(n) > 0)
    askers = sum(1 for n in graph if graph.in_degree(n) > 0)
    both = sum(1 for n in graph if graph.out_degree(n) > 0 and graph.in_degree(n) > 0)
    largest_wcc = max((len(c) for c in nx.weakly_connected_components(graph)), default=0)
    return {
        "nodes": graph.number_of_nodes(),
        "edges": graph.number_of_edges(),
        "total_edge_weight": int(sum(weights)),
        "max_edge_weight": int(max(weights, default=0)),
        "edges_with_weight_1": int(sum(1 for w in weights if w == 1)),
        "users_who_answered_someone": answerers,
        "users_who_received_an_answer": askers,
        "users_who_did_both": both,
        "weakly_connected_components": nx.number_weakly_connected_components(graph),
        "largest_component_nodes": largest_wcc,
        "density": nx.density(graph),
        "reciprocal_edges": int(sum(1 for u, v in graph.edges if graph.has_edge(v, u)) // 2),
        "share_of_answers_by_top_1pct_answerers": _top_share(graph, 0.01),
        "share_of_answerers_with_one_answer": (
            sum(1 for n in graph if graph.out_degree(n, weight="weight") == 1) / answerers
            if answerers else 0.0),
    }


def _top_share(graph: nx.DiGraph, fraction: float) -> float:
    """Share of all answers given by the top `fraction` of answerers (by answers given)."""
    given = sorted((graph.out_degree(n, weight="weight") for n in graph
                    if graph.out_degree(n) > 0), reverse=True)
    if not given:
        return 0.0
    k = max(1, int(len(given) * fraction))
    return sum(given[:k]) / sum(given)
