import pytest

from knowledge_network.services.bloom import (ACM_VERBS, LEVELS, accuracy_report, classify_v1,
                                              classify_v2, inflections, tokenize)


def test_verb_table_has_six_levels_and_known_verbs():
    assert list(ACM_VERBS) == LEVELS
    assert "debug" in ACM_VERBS["Evaluating"] and "design" in ACM_VERBS["Creating"]
    assert "translate" in ACM_VERBS["Understanding"] and "translate" in ACM_VERBS["Analyzing"]


@pytest.mark.parametrize("verb, expected", [
    ("map", {"map", "maps", "mapped", "mapping"}),
    ("debug", {"debug", "debugs", "debugged", "debugging"}),
    ("use", {"use", "uses", "used", "using"}),
    ("apply", {"apply", "applies", "applied", "applying"}),
    ("find", {"find", "finds", "found", "finding"}),
    ("carry out", {"carry out", "carries out", "carried out", "carrying out"}),
])
def test_inflections(verb, expected):
    assert expected <= inflections(verb)


@pytest.mark.parametrize("verb, junk", [("map", "maped"), ("debug", "debuging"),
                                        ("find", "finded"), ("program", "programed")])
def test_no_misspelled_forms(verb, junk):
    assert junk not in inflections(verb)


def test_noun_uses_do_not_count_in_v2_but_do_in_v1():
    title = "Linked list and hash map data structure"
    assert classify_v1(title, "").matched
    assert not classify_v2(title, "").matched
    assert classify_v2(title, "").level == "Applying"   # the default


@pytest.mark.parametrize("text", ["Java programming question", "Convert list to map",
                                  "a list and map", "unit testing of a stack",
                                  "Is list faster than array?", "Find one list",
                                  "The first list is empty"])
def test_noun_forms_need_a_verb_cue(text):
    evidence = classify_v2(text, "").evidence
    assert not {"programming", "map", "testing", "list"} & set(evidence)


def test_verb_uses_still_count_in_v2():
    assert "list" in classify_v2("How to list all keys", "").evidence
    assert "mapping" in classify_v2("x", "I am mapping keys").evidence


def test_v2_phrases():
    assert classify_v2("What is the time complexity of this loop?", "").level == "Analyzing"
    assert classify_v2("Which data structure is best for an LRU cache?", "").level == "Evaluating"
    assert classify_v2("Segmentation fault in my BST insert", "").level == "Evaluating"
    assert classify_v2("How does a hash table work?", "").level == "Understanding"
    assert classify_v2("Design a data structure that supports O(1) getRandom",
                       "").level == "Creating"


def test_overlapping_phrases_count_once():
    scores = classify_v2("most efficient", "").scores
    assert scores["Evaluating"] == 6.0   # one phrase x 3, doubled in the title


def test_how_does_work_stays_in_one_sentence():
    result = classify_v2("x", "How does this compile. I found a workaround.")
    assert not any("work" in e for e in result.evidence if e.startswith('"how'))


def test_ties_go_to_the_higher_level():
    # "explain" (Understanding) and "compare" (Analyzing), one each.
    assert classify_v1("explain compare", "").level == "Analyzing"


def test_tokenize_lowercases_and_keeps_contractions():
    assert tokenize("Can't Find IT") == ["can't", "find", "it"]


def test_accuracy_report():
    rep = accuracy_report(["Applying", "Analyzing", "Creating"],
                          ["Applying", "Evaluating", "Remembering"])
    assert rep["accuracy"] == pytest.approx(1 / 3)
    assert rep["within_one"] == pytest.approx(2 / 3)
    assert rep["confusion"]["Analyzing"]["Evaluating"] == 1
    assert rep["per_level"]["Applying"]["precision"] == 1.0
    with pytest.raises(ValueError):
        accuracy_report(["Applying"], [])
    with pytest.raises(ValueError, match="not Bloom's levels"):
        accuracy_report(["applying"], ["Applying"])
