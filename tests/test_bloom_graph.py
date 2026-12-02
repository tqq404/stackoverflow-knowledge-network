import pandas as pd
import pytest

from knowledge_network.services.bloom_graph import (answerer_profiles, answers_with_levels,
                                                    build_bloom_multigraph, level_edge_summary)
from knowledge_network.services.cleaning import clean
from knowledge_network.services.graph import build_graph


def test_level_edges_add_up_to_the_plain_edge(raw_questions):
    _, answers, users, _ = clean(raw_questions)
    bloom = pd.DataFrame({"question_id": [1, 2, 3, 5],
                          "bloom_v2": ["Applying", "Analyzing", "Applying", "Evaluating"]})
    levels = answers_with_levels(answers, bloom)
    graph = build_graph(answers, users)
    multi = build_bloom_multigraph(levels, graph)
    assert set(multi[2][1]) == {"Applying", "Analyzing"}
    for u, v, data in graph.edges(data=True):
        assert sum(d["weight"] for d in multi[u][v].values()) == data["weight"]
    summary = level_edge_summary(multi).set_index("level")
    assert summary["questions_answered"].sum() == len(answers)

    profile = answerer_profiles(levels, users, top_n=1).iloc[0]
    assert profile["user_id"] == 2 and profile["answers"] == 3
    assert profile["mean_level"] == pytest.approx((3 + 4 + 5) / 3)
    assert profile["higher_order_share"] == pytest.approx(2 / 3)


def test_missing_level_is_an_error(raw_questions):
    _, answers, _, _ = clean(raw_questions)
    bloom = pd.DataFrame({"question_id": [1], "bloom_v2": ["Applying"]})
    with pytest.raises(ValueError, match="no Bloom's level"):
        answers_with_levels(answers, bloom)
