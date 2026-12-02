"""Turn the raw API download into three tidy tables: questions, answers and users.

Cleaning rules (decided in Week 8):
1. Deleted accounts: a question or answer whose owner has no user_id, or whose user_type is
   "does_not_exist", is dropped. Such a user can't be a node in the graph.
2. Self-answers: an answer by the person who asked the question is dropped. It would be a
   self-loop and says nothing about one user helping another.
3. Repeat answers: if one user answered the same question more than once, only one answer is
   kept (highest score, then earliest), so each (answerer, question) pair counts once.
4. A question whose answers were all removed by rules 1 to 3 is kept (its asker still asked
   it, which counts toward their activity) but adds no edge. Its `answers_kept` is 0, and the
   Bloom's graph only uses questions with `answers_kept > 0`.

Question bodies are stored as plain text with code removed (<pre> and <code> blocks), because
the Bloom's classifier reads the words a person wrote, not their code.
"""

from __future__ import annotations

import gzip
import html
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pandas as pd
from bs4 import BeautifulSoup

QUESTION_COLUMNS = [
    "question_id", "title", "body_text", "has_code", "tags", "creation_date", "score",
    "view_count", "answer_count_raw", "answers_kept", "asker_id", "accepted_answer_id", "link",
]
ANSWER_COLUMNS = [
    "answer_id", "question_id", "answerer_id", "asker_id", "score", "is_accepted",
    "creation_date",
]
USER_COLUMNS = ["user_id", "display_name", "reputation", "questions_asked", "answers_given",
                "activity"]


@dataclass
class CleaningReport:
    raw_questions: int = 0
    raw_answers: int = 0
    deleted_askers: int = 0
    answers_on_deleted_askers: int = 0
    deleted_answerers: int = 0
    self_answers: int = 0
    repeat_answers: int = 0
    questions_without_kept_answers: int = 0
    questions: int = 0
    answers: int = 0
    users: int = 0

    def as_markdown(self) -> str:
        rows = [
            ("Raw answered questions downloaded", self.raw_questions),
            ("Raw answers downloaded", self.raw_answers),
            ("Questions dropped: asker's account deleted", self.deleted_askers),
            ("Answers dropped: on those questions", self.answers_on_deleted_askers),
            ("Answers dropped: answerer's account deleted", self.deleted_answerers),
            ("Answers dropped: self-answers", self.self_answers),
            ("Answers dropped: repeat answers by the same user", self.repeat_answers),
            ("**Questions kept**", self.questions),
            ("Kept questions with no answer left (no edge)", self.questions_without_kept_answers),
            ("**Answers kept**", self.answers),
            ("**Users (nodes)**", self.users),
        ]
        lines = ["| Step | Count |", "|---|---:|"]
        lines += [f"| {label} | {value:,} |" for label, value in rows]
        return "\n".join(lines)


def owner_id(owner: dict | None) -> int | None:
    """The user_id of a live account, or None for a deleted or missing one."""
    if not owner or owner.get("user_type") == "does_not_exist":
        return None
    uid = owner.get("user_id")
    return int(uid) if uid is not None else None


def html_to_text(body_html: str) -> tuple[str, bool]:
    """Plain text of a post body with code blocks removed, and whether it had any code."""
    soup = BeautifulSoup(body_html or "", "html.parser")
    code_nodes = soup.find_all(["pre", "code"])
    has_code = bool(code_nodes)
    for node in soup.find_all("pre"):
        node.decompose()
    # Inline <code> (e.g. `arr[i]`) sits inside a sentence; replace it with a space so the
    # words around it don't join together.
    for node in soup.find_all("code"):
        node.replace_with(" ")
    text = soup.get_text(" ")
    return " ".join(text.split()), has_code


def read_jsonl(path: Path) -> Iterable[dict]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def clean(raw_questions: Iterable[dict]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame,
                                                  CleaningReport]:
    report = CleaningReport()
    q_rows, a_rows = [], []
    names: dict[int, tuple[str, int | None]] = {}

    def remember(owner: dict, uid: int) -> None:
        names[uid] = (html.unescape(owner.get("display_name", "")), owner.get("reputation"))

    for q in raw_questions:
        report.raw_questions += 1
        answers = q.get("answers") or []
        report.raw_answers += len(answers)
        asker = owner_id(q.get("owner"))
        if asker is None:
            report.deleted_askers += 1
            report.answers_on_deleted_askers += len(answers)
            continue
        remember(q["owner"], asker)
        body_text, has_code = html_to_text(q.get("body", ""))
        q_rows.append({
            "question_id": q["question_id"],
            "title": html.unescape(q.get("title", "")),
            "body_text": body_text,
            "has_code": has_code,
            "tags": ";".join(q.get("tags", [])),
            "creation_date": pd.to_datetime(q["creation_date"], unit="s", utc=True),
            "score": q.get("score", 0),
            "view_count": q.get("view_count", 0),
            "answer_count_raw": len(answers),
            "answers_kept": 0,
            "asker_id": asker,
            "accepted_answer_id": q.get("accepted_answer_id"),
            "link": q.get("link", ""),
        })
        for a in answers:
            answerer = owner_id(a.get("owner"))
            if answerer is None:
                report.deleted_answerers += 1
                continue
            if answerer == asker:
                report.self_answers += 1
                continue
            remember(a["owner"], answerer)
            a_rows.append({
                "answer_id": a["answer_id"],
                "question_id": q["question_id"],
                "answerer_id": answerer,
                "asker_id": asker,
                "score": a.get("score", 0),
                "is_accepted": bool(a.get("is_accepted", False)),
                "creation_date": pd.to_datetime(a["creation_date"], unit="s", utc=True),
            })

    questions = pd.DataFrame(q_rows, columns=QUESTION_COLUMNS)
    answers = pd.DataFrame(a_rows, columns=ANSWER_COLUMNS)

    # Rule 3: one answer per (question, answerer): best score, then earliest.
    before = len(answers)
    answers = (answers.sort_values(["question_id", "answerer_id", "score", "creation_date"],
                                   ascending=[True, True, False, True])
                      .drop_duplicates(["question_id", "answerer_id"], keep="first"))
    report.repeat_answers = before - len(answers)

    # Rule 4: count the answers each question kept (0 = no edge).
    kept = answers.groupby("question_id").size()
    questions["answers_kept"] = questions["question_id"].map(kept).fillna(0).astype(int)
    report.questions_without_kept_answers = int((questions["answers_kept"] == 0).sum())
    questions = questions.sort_values("question_id").reset_index(drop=True)
    answers = answers.sort_values("answer_id").reset_index(drop=True)
    questions["accepted_answer_id"] = questions["accepted_answer_id"].astype("Int64")

    users = build_users(questions, answers, names)
    report.questions, report.answers, report.users = len(questions), len(answers), len(users)
    return questions, answers, users, report


def build_users(questions: pd.DataFrame, answers: pd.DataFrame,
                names: dict[int, tuple[str, int | None]]) -> pd.DataFrame:
    """One row per user who asked a kept question or wrote a kept answer."""
    asked = questions.groupby("asker_id").size().rename("questions_asked")
    given = answers.groupby("answerer_id").size().rename("answers_given")
    users = pd.concat([asked, given], axis=1).fillna(0).astype(int)
    users.index.name = "user_id"
    users = users.reset_index()
    users["display_name"] = users["user_id"].map(lambda u: names.get(u, ("", None))[0])
    users["reputation"] = users["user_id"].map(lambda u: names.get(u, ("", None))[1]).astype("Int64")
    users["activity"] = users["questions_asked"] + users["answers_given"]
    users = users.sort_values(["activity", "user_id"], ascending=[False, True])
    return users[USER_COLUMNS].reset_index(drop=True)


def load_tables(questions_csv: Path, answers_csv: Path, users_csv: Path):
    questions = pd.read_csv(questions_csv, parse_dates=["creation_date"],
                            keep_default_na=False, na_values={"accepted_answer_id": [""]})
    answers = pd.read_csv(answers_csv, parse_dates=["creation_date"])
    users = pd.read_csv(users_csv, keep_default_na=False,
                        na_values={"reputation": [""]})
    return questions, answers, users
