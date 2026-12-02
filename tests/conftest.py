"""Shared test data: a tiny fake API download. No test touches the network."""

import pytest


def user(uid, name=None, user_type="registered"):
    return {"user_id": uid, "display_name": name or f"u{uid}", "reputation": 10 * uid,
            "user_type": user_type}


def answer(aid, qid, owner, score=0, accepted=False, created=1_600_000_000):
    return {"answer_id": aid, "question_id": qid, "owner": owner, "score": score,
            "is_accepted": accepted, "creation_date": created}


@pytest.fixture
def raw_questions():
    """Five questions covering every cleaning rule.

    q1: asker 1, answered by 2 and 3.             -> 2 answers kept
    q2: asker 1, answered by 2 twice (repeat).     -> 1 kept (score 5)
    q3: asker 4, self-answer + deleted answerer.   -> question kept, 0 answers
    q4: deleted asker, answered by 2.              -> question and answer dropped
    q5: asker 3 (an answerer too), answered by 2.  -> 1 kept
    """
    gone = {"display_name": "gone", "user_type": "does_not_exist"}
    return [
        {"question_id": 1, "title": "How do I reverse a linked list?",
         "body": "<p>I tried this</p><pre><code>def f(): pass</code></pre><p>It fails.</p>",
         "tags": ["data-structures", "python"], "creation_date": 1_600_000_000, "score": 1,
         "view_count": 10, "owner": user(1), "link": "https://so/q/1",
         "answers": [answer(11, 1, user(2)), answer(12, 1, user(3))]},
        {"question_id": 2, "title": "What is the time complexity of heapify?",
         "body": "<p>Is it <code>O(n)</code>?</p>", "tags": ["data-structures"],
         "creation_date": 1_600_000_100, "score": 0, "view_count": 5, "owner": user(1),
         "answers": [answer(21, 2, user(2), score=1), answer(22, 2, user(2), score=5)]},
        {"question_id": 3, "title": "Self answered &amp; lonely", "body": "<p>x</p>",
         "tags": ["data-structures"], "creation_date": 1_600_000_200, "owner": user(4),
         "answers": [answer(31, 3, user(4)), answer(32, 3, gone)]},
        {"question_id": 4, "title": "Deleted asker", "body": "", "tags": ["data-structures"],
         "creation_date": 1_600_000_300, "owner": dict(gone),
         "answers": [answer(41, 4, user(2))]},
        {"question_id": 5, "title": "Which data structure is best for an LRU cache?",
         "body": "<p>Should I use a map?</p>", "tags": ["data-structures"],
         "creation_date": 1_600_000_400, "owner": user(3),
         "answers": [answer(51, 5, user(2), accepted=True)]},
    ]
