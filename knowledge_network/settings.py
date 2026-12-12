"""Project settings: the tag, the date range, file paths and the optional API key."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

REPO_ROOT = Path(__file__).resolve().parent.parent

if load_dotenv is not None:
    load_dotenv(REPO_ROOT / ".env")


def _env(name: str, default: str) -> str:
    value = os.environ.get(name, "").strip()
    return value or default


def _utc(day: str) -> datetime:
    return datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc)


@dataclass(frozen=True)
class Settings:
    tag: str = field(default_factory=lambda: _env("SO_TAG", "data-structures"))
    from_date: datetime = field(default_factory=lambda: _utc(_env("SO_FROM_DATE", "2018-01-01")))
    to_date: datetime = field(default_factory=lambda: _utc(_env("SO_TO_DATE", "2026-10-31")))
    api_key: str = field(default_factory=lambda: _env("STACK_API_KEY", ""))
    display_nodes: int = int(_env("DISPLAY_NODES", "20"))
    seed: int = int(_env("SEED", "329"))

    data_dir: Path = REPO_ROOT / "data"
    results_dir: Path = REPO_ROOT / "results"

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def processed_dir(self) -> Path:
        return self.data_dir / "processed"

    @property
    def labels_dir(self) -> Path:
        return self.data_dir / "labels"

    @property
    def figures_dir(self) -> Path:
        return self.results_dir / "figures"

    @property
    def tables_dir(self) -> Path:
        return self.results_dir / "tables"

    @property
    def raw_questions_path(self) -> Path:
        return self.raw_dir / f"{self.tag}_questions.jsonl.gz"

    @property
    def questions_csv(self) -> Path:
        return self.processed_dir / "questions.csv"

    @property
    def answers_csv(self) -> Path:
        return self.processed_dir / "answers.csv"

    @property
    def users_csv(self) -> Path:
        return self.processed_dir / "users.csv"

    @property
    def bloom_csv(self) -> Path:
        return self.processed_dir / "questions_bloom.csv"

    @property
    def hand_labels_csv(self) -> Path:
        return self.labels_dir / "hand_labels.csv"

    def ensure_dirs(self) -> None:
        for path in (self.raw_dir, self.processed_dir, self.labels_dir,
                     self.figures_dir, self.tables_dir):
            path.mkdir(parents=True, exist_ok=True)


def get_settings() -> Settings:
    return Settings()
