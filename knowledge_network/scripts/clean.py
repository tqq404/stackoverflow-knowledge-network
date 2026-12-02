"""Step 2: clean the raw download into questions.csv, answers.csv and users.csv.

    python -m knowledge_network.scripts.clean

The rules are in knowledge_network/services/cleaning.py. Also writes
results/tables/cleaning_summary.md with how many rows each rule removed.
"""

from __future__ import annotations

from knowledge_network.services.cleaning import clean, read_jsonl
from knowledge_network.settings import get_settings


def main() -> None:
    settings = get_settings()
    settings.ensure_dirs()
    if not settings.raw_questions_path.exists():
        raise SystemExit(f"{settings.raw_questions_path} not found: run the fetch step first.")
    questions, answers, users, report = clean(read_jsonl(settings.raw_questions_path))
    questions.to_csv(settings.questions_csv, index=False)
    answers.to_csv(settings.answers_csv, index=False)
    users.to_csv(settings.users_csv, index=False)
    summary = settings.tables_dir / "cleaning_summary.md"
    summary.write_text(f"# Cleaning summary [{settings.tag}], "
                       f"{settings.from_date:%Y-%m-%d} to {settings.to_date:%Y-%m-%d}\n\n"
                       + report.as_markdown() + "\n", encoding="utf-8")
    print(report.as_markdown())


if __name__ == "__main__":
    main()
