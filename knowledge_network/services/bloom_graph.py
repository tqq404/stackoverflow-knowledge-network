"""The Bloom's version of the answer network, and who answers which levels.

In the plain graph, u -> v has weight = questions of v that u answered. Here that edge is split
by the Bloom's level of each question: one edge per (u, v, level), keyed by the level, with
weight = how many of those questions were at that level. The weights of a pair's level edges
add up to the plain edge's weight.
"""

from __future__ import annotations

import networkx as nx
import pandas as pd

from knowledge_network.services.bloom import LEVEL_INDEX, LEVELS


def answers_with_levels(answers: pd.DataFrame, bloom: pd.DataFrame,
                        level_column: str = "bloom_v2") -> pd.DataFrame:
    merged = answers.merge(bloom[["question_id", level_column]], on="question_id", how="left",
                           validate="many_to_one")
    missing = merged[level_column].isna().sum()
    if missing:
        raise ValueError(f"{missing} answers have no Bloom's level: rerun the classify step")
    return merged.rename(columns={level_column: "level"})


def build_bloom_multigraph(answers_levels: pd.DataFrame, graph: nx.DiGraph) -> nx.MultiDiGraph:
    """Same nodes (and attributes) as `graph`; one edge per (answerer, asker, level)."""
    multi = nx.MultiDiGraph()
    multi.add_nodes_from(graph.nodes(data=True))
    triples = answers_levels.groupby(["answerer_id", "asker_id", "level"]).size()
    for (answerer, asker, level), count in triples.items():
        multi.add_edge(int(answerer), int(asker), key=level, weight=int(count))
    return multi


def level_subgraph(multi: nx.MultiDiGraph, nodes: list[int]) -> nx.MultiDiGraph:
    return multi.subgraph(nodes).copy()


def level_edge_summary(multi: nx.MultiDiGraph) -> pd.DataFrame:
    """Per level: edges, questions answered, distinct answerers and askers."""
    rows = []
    for level in LEVELS:
        edges = [(u, v, d["weight"]) for u, v, k, d in multi.edges(keys=True, data=True)
                 if k == level]
        rows.append({
            "level": level,
            "edges": len(edges),
            "questions_answered": sum(w for *_, w in edges),
            "answerers": len({u for u, _, _ in edges}),
            "askers": len({v for _, v, _ in edges}),
        })
    return pd.DataFrame(rows)


def answerer_profiles(answers_levels: pd.DataFrame, users: pd.DataFrame,
                      top_n: int = 15) -> pd.DataFrame:
    """Level mix of the `top_n` answerers by answers given.

    `mean_level` puts the levels on a 1-6 scale (Remembering = 1 ... Creating = 6) and averages
    over a user's answered questions. `higher_order_share` is the share at Analyzing or above.
    """
    top = users.sort_values(["answers_given", "user_id"], ascending=[False, True]).head(top_n)
    names = dict(zip(users["user_id"], users["display_name"]))
    part = answers_levels[answers_levels["answerer_id"].isin(top["user_id"])]
    counts = part.groupby(["answerer_id", "level"]).size().unstack(fill_value=0)
    counts = counts.reindex(columns=LEVELS, fill_value=0).reindex(top["user_id"], fill_value=0)
    total = counts.sum(axis=1)
    shares = counts.div(total.where(total > 0, 1), axis=0)
    scale = pd.Series({lvl: LEVEL_INDEX[lvl] + 1 for lvl in LEVELS})
    profile = shares.copy()
    profile.insert(0, "answers", total)
    profile.insert(0, "display_name", [names.get(u, str(u)) for u in profile.index])
    profile["mean_level"] = (counts * scale).sum(axis=1) / total.where(total > 0, 1)
    profile["higher_order_share"] = shares[["Analyzing", "Evaluating", "Creating"]].sum(axis=1)
    profile.index.name = "user_id"
    return profile.reset_index()


def top_vs_rest(answers_levels: pd.DataFrame, users: pd.DataFrame, top_n: int = 15,
                min_answers: int = 10) -> dict:
    """Do the busiest answerers take harder questions than everyone else?

    Compares the answers of the `top_n` answerers with all other answers (mean level and
    share at Analyzing or above, with a chi-square test on that share), and gives the Spearman
    correlation between how many answers a user gave and their mean level, over users with at
    least `min_answers` answers.
    """
    from scipy.stats import chi2_contingency, spearmanr

    top = set(users.sort_values(["answers_given", "user_id"], ascending=[False, True])
              .head(top_n)["user_id"])
    scale = answers_levels["level"].map(lambda lvl: LEVEL_INDEX[lvl] + 1)
    higher = scale >= LEVEL_INDEX["Analyzing"] + 1
    is_top = answers_levels["answerer_id"].isin(top)
    table = [[int((higher & is_top).sum()), int((~higher & is_top).sum())],
             [int((higher & ~is_top).sum()), int((~higher & ~is_top).sum())]]
    chi2, p_share, _, _ = chi2_contingency(table)
    per_user = scale.groupby(answers_levels["answerer_id"]).agg(["size", "mean"])
    busy = per_user[per_user["size"] >= min_answers]
    rho, p_rho = spearmanr(busy["size"], busy["mean"]) if len(busy) > 2 else (float("nan"),) * 2
    return {
        "top_answers": int(is_top.sum()),
        "top_mean_level": float(scale[is_top].mean()),
        "rest_mean_level": float(scale[~is_top].mean()),
        "top_higher_order_share": float(higher[is_top].mean()),
        "rest_higher_order_share": float(higher[~is_top].mean()),
        "chi2_p_value": float(p_share),
        "answerers_with_min_answers": int(len(busy)),
        "spearman_answers_vs_mean_level": float(rho),
        "spearman_p_value": float(p_rho),
    }


def overall_mean_level(answers_levels: pd.DataFrame) -> float:
    scale = answers_levels["level"].map(lambda lvl: LEVEL_INDEX[lvl] + 1)
    return float(scale.mean()) if len(scale) else 0.0

