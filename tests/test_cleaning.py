from knowledge_network.services.cleaning import clean, html_to_text, owner_id


def test_owner_id_rejects_deleted_accounts():
    assert owner_id({"user_type": "does_not_exist", "display_name": "x"}) is None
    assert owner_id({"user_type": "registered"}) is None
    assert owner_id(None) is None
    assert owner_id({"user_id": 7, "user_type": "registered"}) == 7


def test_html_to_text_drops_code_but_keeps_sentences():
    text, has_code = html_to_text(
        "<p>Use <code>arr[i]</code> here</p><pre>int x;</pre><p>Done</p>")
    assert has_code
    assert "int x" not in text and "arr" not in text
    assert text == "Use here Done"


def test_clean_applies_every_rule(raw_questions):
    questions, answers, users, report = clean(raw_questions)
    assert report.raw_questions == 5 and report.raw_answers == 8
    assert report.deleted_askers == 1 and report.answers_on_deleted_askers == 1
    assert report.self_answers == 1
    assert report.deleted_answerers == 1
    assert report.repeat_answers == 1
    assert list(questions["question_id"]) == [1, 2, 3, 5]
    assert report.questions_without_kept_answers == 1
    assert sorted(answers["answer_id"]) == [11, 12, 22, 51]  # the repeat keeps score 5
    assert not (answers["answerer_id"] == answers["asker_id"]).any()
    assert not answers.duplicated(["question_id", "answerer_id"]).any()
    assert questions.set_index("question_id").loc[3, "title"] == "Self answered & lonely"


def test_users_activity_counts(raw_questions):
    _, _, users, _ = clean(raw_questions)
    by_id = users.set_index("user_id")
    assert by_id.loc[1, "questions_asked"] == 2 and by_id.loc[1, "answers_given"] == 0
    assert by_id.loc[2, "answers_given"] == 3          # q1, q2 (once), q5
    assert by_id.loc[3, "activity"] == 2               # asked q5, answered q1
    assert by_id.loc[4, "questions_asked"] == 1        # q3 kept with no answers
    assert (by_id["activity"] == by_id["questions_asked"] + by_id["answers_given"]).all()
