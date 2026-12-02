import networkx as nx
import pandas as pd

from knowledge_network.services.cleaning import clean
from knowledge_network.services.graph import build_graph, graph_summary, select_display_nodes
from knowledge_network.services.metrics import node_measures


def test_edges_point_from_answerer_to_asker(raw_questions):
    _, answers, users, _ = clean(raw_questions)
    g = build_graph(answers, users)
    assert g.has_edge(2, 1) and not g.has_edge(1, 2)
    assert g[2][1]["weight"] == 2      # user 2 answered q1 and q2 of user 1
    assert g[3][1]["weight"] == 1
    assert g[2][3]["weight"] == 1
    assert g.number_of_nodes() == 4    # user 4 is a node with no edges
    assert nx.number_of_selfloops(g) == 0
    assert graph_summary(g)["total_edge_weight"] == len(answers)


def star_graph():
    """Answerer 1 answers 10 (twice), 11, 12, 13; answerer 2 answers 20 and 10.
    A separate pair 30 -> 31 forms a second component."""
    users = pd.DataFrame({
        "user_id": [1, 2, 10, 11, 12, 13, 20, 30, 31],
        "display_name": list("ABCDEFGHI"),
        "questions_asked": [0, 0, 3, 1, 1, 1, 1, 0, 1],
        "answers_given": [5, 2, 0, 0, 0, 0, 0, 1, 0],
    })
    users["activity"] = users["questions_asked"] + users["answers_given"]
    answers = pd.DataFrame({
        "answerer_id": [1, 1, 1, 1, 1, 2, 2, 30],
        "asker_id":    [10, 10, 11, 12, 13, 20, 10, 31],
    })
    return build_graph(answers, users)


def test_display_selection_gives_every_answerer_an_edge():
    g = star_graph()
    nodes = select_display_nodes(g, n_nodes=4, n_answerers=2)
    assert nodes[:2] == [1, 2]
    assert len(nodes) == 4 and len(set(nodes)) == 4
    shown = g.subgraph(nodes)
    assert all(shown.degree(n) > 0 for n in nodes)
    assert 10 in nodes   # most answers received from the chosen answerers


def test_display_selection_handles_small_graphs():
    g = star_graph()
    assert len(select_display_nodes(g, n_nodes=50, n_answerers=6)) <= g.number_of_nodes()
    assert select_display_nodes(g, n_nodes=0) == []


def test_measures_follow_edge_direction():
    g = star_graph()
    m = node_measures(g).set_index("user_id")
    n = g.number_of_nodes()
    assert m.loc[1, "out_degree_centrality"] == 4 / (n - 1)
    assert m.loc[10, "in_degree_centrality"] == 2 / (n - 1)
    assert m.loc[1, "authority"] == 0 and m.loc[10, "hub"] == 0
    assert m["hub"].idxmax() == 1 and m["authority"].idxmax() == 10
    assert abs(m["hub"].sum() - 1) < 1e-9 and abs(m["authority"].sum() - 1) < 1e-9


def test_zero_scores_have_no_rank():
    m = node_measures(star_graph()).set_index("user_id")
    # 30 -> 31 is outside the main component: HITS gives it exactly 0 and no rank.
    assert m.loc[30, "hub"] == 0 and pd.isna(m.loc[30, "hub_rank"])
    assert not m.loc[30, "in_largest_component"] and m.loc[1, "in_largest_component"]
    assert m.loc[1, "hub_rank"] == 1
    assert pd.isna(m.loc[1, "authority_rank"])
    assert m.loc[1, "in_hits_block"] and not m.loc[30, "in_hits_block"]
