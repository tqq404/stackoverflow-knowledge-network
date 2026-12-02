"""Network measures, always computed on the FULL graph and then reported for the shown nodes.

Edge direction is answerer -> asker, which decides how to read each measure:

- In-degree centrality: share of other users who answered this user. High = an asker who got
  help from many different people.
- Out-degree centrality: share of other users this user answered. High = a helper who reached
  many different askers.
- HITS hub: a hub points to good authorities. Here, a user who answers the askers that other
  strong answerers also answer. Hubs are the helpers at the centre of the network.
- HITS authority: an authority is pointed to by good hubs. Here, an asker answered by the
  strongest helpers. It means "well-served asker", not "expert", because of the edge direction.

Degree centrality counts distinct partners (unweighted, divided by n - 1, as in NetworkX).
HITS uses edge weights (number of questions answered).
"""

from __future__ import annotations

import networkx as nx
import pandas as pd


def hits(graph: nx.DiGraph, max_iter: int = 1000, tol: float = 1e-10) -> tuple[dict, dict]:
    """Weighted HITS on the whole graph. Scores of each kind sum to 1.

    HITS keeps only the principal eigenvector of A·Aᵀ (hubs) and Aᵀ·A (authorities). Those
    matrices split into blocks: answerers linked through askers they share, and askers linked
    through answerers they share. All the score lands in one block (`hits_block`); everyone
    outside it gets exactly 0 in theory and rounding noise (e.g. 1e-58) in practice, so their
    scores are set to 0 here.
    """
    if graph.number_of_edges() == 0:
        zero = {n: 0.0 for n in graph}
        return zero, zero
    hubs, authorities = nx.hits(graph, max_iter=max_iter, tol=tol, normalized=True)
    hub_block, authority_block = hits_block(graph, hubs)
    hubs = {n: (v if n in hub_block else 0.0) for n, v in hubs.items()}
    authorities = {n: (v if n in authority_block else 0.0) for n, v in authorities.items()}
    return hubs, authorities


def hits_block(graph: nx.DiGraph, hubs: dict) -> tuple[set, set]:
    """The answerers and askers in the block that holds the HITS score.

    Each edge u -> v joins "u as hub" to "v as authority" in a bipartite graph; its connected
    components are the blocks of A·Aᵀ and Aᵀ·A. The block whose hubs carry the most score is
    the one HITS picked.
    """
    split = nx.Graph()
    split.add_edges_from((("hub", u), ("auth", v)) for u, v in graph.edges)
    best, best_score = set(), -1.0
    for component in nx.connected_components(split):
        score = sum(hubs.get(n, 0.0) for side, n in component if side == "hub")
        if score > best_score:
            best, best_score = component, score
    return ({n for side, n in best if side == "hub"},
            {n for side, n in best if side == "auth"})


def node_measures(graph: nx.DiGraph) -> pd.DataFrame:
    """One row per user with every measure, plus rank among all users (1 = highest)."""
    in_c = nx.in_degree_centrality(graph)
    out_c = nx.out_degree_centrality(graph)
    hubs, auths = hits(graph)
    rows = []
    for node, attrs in graph.nodes(data=True):
        rows.append({
            "user_id": node,
            "display_name": attrs.get("name", ""),
            "questions_asked": attrs.get("questions_asked", 0),
            "answers_given": attrs.get("answers_given", 0),
            "activity": attrs.get("activity", 0),
            "in_degree": graph.in_degree(node),
            "out_degree": graph.out_degree(node),
            "in_weight": graph.in_degree(node, weight="weight"),
            "out_weight": graph.out_degree(node, weight="weight"),
            "in_degree_centrality": in_c[node],
            "out_degree_centrality": out_c[node],
            "hub": hubs[node],
            "authority": auths[node],
        })
    table = pd.DataFrame(rows)
    largest = max(nx.weakly_connected_components(graph), key=len, default=set())
    table["in_largest_component"] = table["user_id"].isin(largest)
    table["in_hits_block"] = (table["hub"] > 0) | (table["authority"] > 0)
    # Rank only users with a score above 0 (1 = highest, ties share the best rank); a user
    # with 0 has no rank (<NA>), because ordering zeros would be meaningless.
    for col in ("in_degree_centrality", "out_degree_centrality", "hub", "authority"):
        ranks = table[col].where(table[col] > 0).rank(ascending=False, method="min")
        table[f"{col}_rank"] = ranks.astype("Int64")
    return table.sort_values("activity", ascending=False).reset_index(drop=True)


def role(row: pd.Series) -> str:
    """A plain-words role for a user, from what they did in the cleaned data."""
    if row["answers_given"] and row["questions_asked"]:
        return "answers and asks"
    return "answerer" if row["answers_given"] else "asker"
